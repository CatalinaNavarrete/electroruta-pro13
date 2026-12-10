from .models import EventoPendienteMongo
from .cola_mongo import enviar_evento_pendiente

from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from .models import Estacion, Cargador
import uuid
from django.db import IntegrityError
from .models import EventoProcesado
import logging
from inventario.mongo import obtener_coleccion_eventos
from .forms import IncidenciaForm, EstadoIncidenciaForm
from .models import Incidencia
from django.core.exceptions import ValidationError
from django.http import HttpResponseBadRequest
from .servicios_sesiones import actualizar_estado_con_sesion
from .auditoria import registrar_cambio

logger = logging.getLogger(__name__)

def disponibilidad(request):
    return render(request, "inventario/disponibilidad.html")


def api_cargadores(request):
    estaciones = Estacion.objects.filter(
        activa=True
    ).prefetch_related("cargadores").order_by("codigo")

    resultado = []

    for estacion in estaciones:
        cargadores = [
            {
                "codigo": cargador.codigo,
                "potencia_kw": float(cargador.potencia_kw),
                "estado": cargador.estado,
                "actualizado_en": cargador.actualizado_en.isoformat(),
            }
            for cargador in estacion.cargadores.all()
            if cargador.activo
        ]

        resultado.append({
            "codigo": estacion.codigo,
            "nombre": estacion.nombre,
            "direccion": estacion.direccion,
            "cargadores": cargadores,
        })

    return JsonResponse({"estaciones": resultado})


from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from django.utils import timezone
from .models import Cargador


def puede_cambiar_estado(usuario):
    return (
        usuario.is_superuser
        or usuario.groups.filter(
            name__in=["Administrador", "Técnico"]
        ).exists()
    )


@login_required
def panel_estados(request):
    if not puede_cambiar_estado(request.user):
        raise PermissionDenied

    cargadores = Cargador.objects.filter(
        activo=True,
        estacion__activa=True
    ).select_related("estacion").order_by("codigo")

    return render(
        request,
        "inventario/panel_estados.html",
        {
            "cargadores": cargadores,
            "estados": Cargador.ESTADOS,
        }
    )



@login_required
@require_POST
def cambiar_estado(request, cargador_id):
    if not puede_cambiar_estado(request.user):
        raise PermissionDenied

    cargador = get_object_or_404(
        Cargador,
        pk=cargador_id,
        activo=True,
        estacion__activa=True
    )

    nuevo_estado = request.POST.get("estado")

    estados_validos = [
        codigo for codigo, nombre in Cargador.ESTADOS
    ]

    if nuevo_estado not in estados_validos:
        raise PermissionDenied("Estado no permitido")

    try:
        actualizar_estado_con_sesion(
            cargador_id=cargador.pk,
            nuevo_estado=nuevo_estado,
            usuario=request.user, origen="panel"
        )
    except ValidationError as error:
        return HttpResponseBadRequest(
            "; ".join(error.messages)
        )

    return redirect("panel_estados")


from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from .models import Estacion, Cargador, Tarifa


@login_required
def panel_inventario(request):
    usuario = request.user

    if not usuario.has_perms([
        "inventario.view_estacion",
        "inventario.view_cargador",
        "inventario.view_tarifa",
    ]):
        raise PermissionDenied

    estaciones = Estacion.objects.all().order_by(
        "codigo"
    ).prefetch_related("cargadores", "tarifas")

    datos = []

    for estacion in estaciones:
        tarifa = next(
            (
                t for t in estacion.tarifas.all()
                if t.vigente_hasta is None
            ),
            None
        )

        datos.append({
            "estacion": estacion,
            "cargadores": list(estacion.cargadores.all()),
            "tarifa": tarifa,
        })

    puede_administrar = usuario.has_perm(
        "inventario.change_estacion"
    ) and usuario.has_perm(
        "inventario.change_tarifa"
    )

    return render(
        request,
        "inventario/panel_inventario.html",
        {
            "datos": datos,
            "puede_administrar": puede_administrar,
        }
    )

import json
import os
import secrets

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.db import transaction



@csrf_exempt
@require_POST
def api_cambiar_estado(request):
    clave_esperada = os.getenv("ESTACION_API_KEY", "")
    clave_recibida = request.headers.get("X-API-Key", "")

    if (
        not clave_esperada
        or not secrets.compare_digest(
            clave_recibida, clave_esperada
        )
    ):
        return JsonResponse(
            {"error": "No autorizado"},
            status=401
        )

    try:
        datos = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"error": "JSON inválido"},
            status=400
        )

    if not isinstance(datos, dict):
        return JsonResponse(
            {"error": "Se requiere un objeto JSON"},
            status=400
        )

    codigo = datos.get("codigo")
    nuevo_estado = datos.get("estado")
    identificador = datos.get("event_id")

    if not isinstance(codigo, str) or not codigo:
        return JsonResponse(
            {"error": "Código de cargador obligatorio"},
            status=400
        )

    estados_validos = [
        valor for valor, nombre in Cargador.ESTADOS
    ]

    if nuevo_estado not in estados_validos:
        return JsonResponse(
            {"error": "Estado no válido"},
            status=400
        )

    try:
        identificador = uuid.UUID(str(identificador))
    except (ValueError, TypeError, AttributeError):
        return JsonResponse(
            {"error": "event_id debe ser un UUID válido"},
            status=400
        )

    
    try:
        with transaction.atomic():
            cargador = Cargador.objects.select_for_update().filter(
                codigo=codigo,
                activo=True,
                estacion__activa=True
            ).first()

            if cargador is None:
                return JsonResponse(
                    {"error": "Cargador no encontrado"},
                    status=404
                )

            if EventoProcesado.objects.filter(
                event_id=identificador
            ).exists():
                return JsonResponse(
                    {"error": "Evento duplicado"},
                    status=409
                )

            EventoProcesado.objects.create(
                event_id=identificador,
                cargador=cargador,
                estado=nuevo_estado
            )

            actualizar_estado_con_sesion(
                cargador_id=cargador.pk,
                nuevo_estado=nuevo_estado,
                origen="api_estacion", event_id=identificador
            )

            # El evento pendiente se crea en la misma transacción.
            EventoPendienteMongo.objects.create(
                evento=EventoProcesado.objects.get(event_id=identificador),
                payload={
                    "event_id": str(identificador),
                    "codigo": codigo,
                    "estado": nuevo_estado,
                    "fecha": timezone.now().isoformat(),
                    "origen": "api_estacion",
                },
            )

    except ValidationError as error:
        return JsonResponse(
            {"error": "; ".join(error.messages)},
            status=400
        )

    except IntegrityError:
        if EventoProcesado.objects.filter(
            event_id=identificador
        ).exists():
            return JsonResponse(
                {"error": "Evento duplicado"},
                status=409
            )
        raise
    # PostgreSQL ya confirmó el evento. MongoDB se puede reintentar.
    enviar_evento_pendiente(identificador)

    return JsonResponse({
        "mensaje": "Estado actualizado correctamente",
        "event_id": str(identificador),
        "codigo": cargador.codigo,
        "estado": nuevo_estado
    })
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET
from django.http import JsonResponse
from pymongo.errors import PyMongoError


@login_required
@require_GET
def api_historial_cargador(request, codigo):
    if not request.user.has_perm("inventario.view_cargador"):
        return JsonResponse(
            {"error": "No tienes permisos para consultar el historial"},
            status=403
        )

    try:
        pagina = int(request.GET.get("pagina", 1))
    except (ValueError, TypeError):
        return JsonResponse(
            {"error": "La página debe ser un número entero"},
            status=400
        )

    if pagina < 1:
        return JsonResponse(
            {"error": "La página debe ser mayor que cero"},
            status=400
        )

    try:
        coleccion = obtener_coleccion_eventos()
        filtro = {"codigo": codigo}
        total_registros = coleccion.count_documents(filtro)

        eventos = (
            coleccion.find(filtro, {"_id": 0})
            .sort([("fecha", -1), ("event_id", -1)])
            .skip((pagina - 1) * 100)
            .limit(100)
        )

        historial = []

        for evento in eventos:
            fecha = evento.get("fecha")

            historial.append({
                "event_id": evento.get("event_id"),
                "codigo": evento.get("codigo"),
                "estado": evento.get("estado"),
                "fecha": fecha.isoformat() if fecha else None,
                "origen": evento.get("origen"),
            })

        return JsonResponse({
            "codigo": codigo,
            "pagina": pagina,
            "por_pagina": 100,
            "total_registros": total_registros,
            "total_paginas": (total_registros + 99) // 100,
            "eventos": historial
        })

    except PyMongoError:
        return JsonResponse(
            {"error": "No fue posible consultar MongoDB"},
            status=503
        )

@login_required
def panel_incidencias(request):
    usuario = request.user

    if not usuario.has_perm("inventario.view_incidencia"):
        raise PermissionDenied

    if request.method == "POST":
        if not usuario.has_perm("inventario.add_incidencia"):
            raise PermissionDenied

        formulario = IncidenciaForm(request.POST)

        if formulario.is_valid():
            from django.db import transaction
            with transaction.atomic():
                incidencia = formulario.save()
                registrar_cambio(
                    entidad="incidencia", identificador=incidencia.pk,
                    campo="creacion", anterior="", nuevo=incidencia.estado,
                    usuario=request.user, origen="panel",
                )
            return redirect("panel_incidencias")
    else:
        formulario = IncidenciaForm()

    incidencias = Incidencia.objects.select_related(
        "cargador"
    ).order_by("-creada_en")

    return render(
        request,
        "inventario/panel_incidencias.html",
        {
            "formulario": formulario,
            "incidencias": incidencias,
            "puede_crear": usuario.has_perm(
                "inventario.add_incidencia"
            ),
            "puede_editar": usuario.has_perm(
    "inventario.change_incidencia"
),
        }
    )
    
@login_required
@require_POST
def actualizar_estado_incidencia(request, incidencia_id):
    if not request.user.has_perm("inventario.change_incidencia"):
        raise PermissionDenied

    incidencia = get_object_or_404(
        Incidencia,
        pk=incidencia_id
    )

    formulario = EstadoIncidenciaForm(
        request.POST,
        instance=incidencia
    )

    if formulario.is_valid():
        from django.db import transaction
        with transaction.atomic():
            incidencia_actual = Incidencia.objects.select_for_update().get(pk=incidencia.pk)
            anterior = incidencia_actual.estado
            nuevo = formulario.cleaned_data["estado"]
            if anterior != nuevo:
                incidencia_actual.estado = nuevo
                incidencia_actual.save(update_fields=["estado", "actualizada_en"])
                registrar_cambio(
                    entidad="incidencia", identificador=incidencia_actual.pk,
                    campo="estado", anterior=anterior, nuevo=nuevo,
                    usuario=request.user, origen="panel",
                )

    return redirect("panel_incidencias")
