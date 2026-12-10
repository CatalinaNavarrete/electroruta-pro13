"""API de sesiones y mediciones simuladas, conforme a EVA 2.

Se conserva la API de estados y las sesiones calculadas por tiempo existentes.
La entrada de kWh de la estación se valida y el importe siempre se calcula en servidor.
"""
import json
import os
import secrets
import uuid
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .cola_mongo import enviar_evento_pendiente
from .models import Cargador, EventoPendienteMongo, EventoProcesado, Sesion
from .servicios_sesiones import actualizar_estado_con_sesion


def _error(mensaje, status=400):
    return JsonResponse({"error": mensaje}, status=status)


def _peticion(request):
    """Devuelve (datos, error). No incluye claves en errores ni logs."""
    esperada = os.getenv("ESTACION_API_KEY", "")
    recibida = request.headers.get("X-API-Key", "")
    if not esperada or not secrets.compare_digest(recibida, esperada):
        return None, _error("No autorizado", 401)
    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, _error("JSON inválido")
    if not isinstance(datos, dict):
        return None, _error("Se requiere un objeto JSON")
    if not isinstance(datos.get("codigo"), str) or not datos["codigo"].strip():
        return None, _error("Código de cargador obligatorio")
    try:
        datos["event_id"] = uuid.UUID(str(datos.get("event_id")))
    except (ValueError, TypeError, AttributeError):
        return None, _error("event_id debe ser un UUID válido")
    return datos, None


def _kwh(valor):
    if valor is None or isinstance(valor, bool):
        raise ValueError("kwh es obligatorio y debe ser no negativo")
    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("kwh debe ser un número válido")
    if not numero.is_finite() or numero < 0 or numero > Decimal("999999999"):
        raise ValueError("kwh debe ser no negativo y finito")
    return numero.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _guardar_evento(*, cargador, event_id, tipo, datos):
    """Debe invocarse dentro de una transacción PostgreSQL."""
    evento = EventoProcesado.objects.create(
        event_id=event_id, cargador=cargador, estado=cargador.estado,
    )
    EventoPendienteMongo.objects.create(
        evento=evento,
        payload={
            "event_id": str(event_id), "codigo": cargador.codigo,
            "estado": cargador.estado, "fecha": timezone.now().isoformat(),
            "origen": "api_estacion", "tipo": tipo, "datos": datos,
        },
    )


@csrf_exempt
@require_POST
def api_sesiones(request):
    """POST tipo=sesion_inicio o sesion_fin, codigo, event_id y kwh al finalizar."""
    datos, error = _peticion(request)
    if error is not None:
        return error
    tipo = datos.get("tipo")
    if tipo not in ("sesion_inicio", "sesion_fin"):
        return _error("tipo debe ser sesion_inicio o sesion_fin")
    try:
        energia = _kwh(datos.get("kwh")) if tipo == "sesion_fin" else None
    except (ValueError, InvalidOperation) as exc:
        return _error(str(exc))

    event_id = datos["event_id"]
    try:
        with transaction.atomic():
            cargador = Cargador.objects.select_for_update().filter(
                codigo=datos["codigo"], activo=True, estacion__activa=True,
            ).first()
            if cargador is None:
                return _error("Cargador no encontrado", 404)
            if EventoProcesado.objects.filter(event_id=event_id).exists():
                return _error("Evento duplicado", 409)
            if tipo == "sesion_inicio":
                if cargador.estado != "disponible":
                    return _error("El cargador no está disponible", 409)
                cargador = actualizar_estado_con_sesion(
                    cargador.pk, "en_uso", origen="api_estacion", event_id=event_id,
                )
                sesion = Sesion.objects.get(cargador=cargador, fin__isnull=True)
            else:
                if cargador.estado != "en_uso":
                    return _error("El cargador no tiene una sesión en curso", 409)
                sesion = Sesion.objects.select_for_update().filter(
                    cargador=cargador, fin__isnull=True,
                ).first()
                if sesion is None:
                    return _error("No existe una sesión abierta", 409)
                if energia < sesion.kwh:
                    return _error("kwh finales inferiores a la última medición")
                cargador = actualizar_estado_con_sesion(
                    cargador.pk, "disponible", origen="api_estacion", event_id=event_id,
                )
                sesion.refresh_from_db()
                # La potencia × tiempo es un respaldo, pero el cierre explícito
                # de la estación manda los kWh definitivos.
                sesion.kwh = energia
                sesion.monto = (energia * sesion.tarifa_aplicada).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP,
                )
                sesion.save(update_fields=["kwh", "monto"])
            _guardar_evento(
                cargador=cargador, event_id=event_id, tipo=tipo,
                datos={"kwh": str(energia)} if energia is not None else {},
            )
            respuesta = {
                "event_id": str(event_id), "codigo": cargador.codigo,
                "tipo": tipo, "estado": cargador.estado,
                "sesion_id": sesion.pk,
            }
            if tipo == "sesion_fin":
                respuesta.update({"kwh": str(sesion.kwh), "monto": str(sesion.monto)})
    except ValidationError as exc:
        return _error("; ".join(exc.messages))
    except IntegrityError:
        if EventoProcesado.objects.filter(event_id=event_id).exists():
            return _error("Evento duplicado", 409)
        raise
    enviar_evento_pendiente(event_id)
    return JsonResponse(respuesta, status=201 if tipo == "sesion_inicio" else 200)


@csrf_exempt
@require_POST
def api_mediciones(request):
    """POST codigo, event_id, kwh (acumulados desde el inicio de sesión)."""
    datos, error = _peticion(request)
    if error is not None:
        return error
    try:
        energia = _kwh(datos.get("kwh"))
    except (ValueError, InvalidOperation) as exc:
        return _error(str(exc))
    event_id = datos["event_id"]
    try:
        with transaction.atomic():
            cargador = Cargador.objects.select_for_update().filter(
                codigo=datos["codigo"], activo=True, estacion__activa=True,
            ).first()
            if cargador is None:
                return _error("Cargador no encontrado", 404)
            if EventoProcesado.objects.filter(event_id=event_id).exists():
                return _error("Evento duplicado", 409)
            if cargador.estado != "en_uso":
                return _error("El cargador no tiene una sesión en curso", 409)
            sesion = Sesion.objects.select_for_update().filter(
                cargador=cargador, fin__isnull=True,
            ).first()
            if sesion is None:
                return _error("No existe una sesión abierta", 409)
            if energia < sesion.kwh:
                return _error("kwh acumulados no pueden disminuir")
            sesion.kwh = energia
            sesion.save(update_fields=["kwh"])
            _guardar_evento(
                cargador=cargador, event_id=event_id, tipo="medicion",
                datos={"kwh": str(energia)},
            )
    except IntegrityError:
        if EventoProcesado.objects.filter(event_id=event_id).exists():
            return _error("Evento duplicado", 409)
        raise
    enviar_evento_pendiente(event_id)
    return JsonResponse({
        "event_id": str(event_id), "codigo": cargador.codigo,
        "tipo": "medicion", "kwh": str(energia),
    }, status=201)
