
from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Cargador, Sesion, Tarifa
from .auditoria import registrar_cambio


@transaction.atomic
def actualizar_estado_con_sesion(cargador_id, nuevo_estado, fecha=None, *, usuario=None, origen="sistema", event_id=None):
    """
    Actualiza un cargador y gestiona su sesión de carga.

    El bloqueo de la fila evita que dos solicitudes simultáneas
    cambien el mismo cargador al mismo tiempo.
    """
    fecha = fecha or timezone.now()

    estados_validos = [codigo for codigo, _ in Cargador.ESTADOS]

    if nuevo_estado not in estados_validos:
        raise ValidationError("Estado de cargador no válido.")

    cargador = Cargador.objects.select_for_update().get(
        pk=cargador_id
    )

    estado_anterior = cargador.estado

    # Si no cambia el estado, no se crea ni cierra una sesión.
    if estado_anterior == nuevo_estado:
        return cargador

    # Apertura de sesión.
    if nuevo_estado == "en_uso":
        tarifa = Tarifa.objects.filter(
            estacion=cargador.estacion,
            vigente_hasta__isnull=True
        ).first()

        if tarifa is None:
            raise ValidationError(
                "La estación no tiene una tarifa vigente."
            )

        if Sesion.objects.filter(
            cargador=cargador,
            fin__isnull=True
        ).exists():
            raise ValidationError(
                "El cargador ya tiene una sesión abierta."
            )

        Sesion.objects.create(
            cargador=cargador,
            inicio=fecha,
            tarifa_aplicada=tarifa.precio_kwh,
            potencia_kw=cargador.potencia_kw
        )

    # Cierre de sesión cuando el cargador deja de estar en uso.
    elif estado_anterior == "en_uso":
        sesion = Sesion.objects.filter(
            cargador=cargador,
            fin__isnull=True
        ).first()

        if sesion is None:
            raise ValidationError(
                "El cargador está en uso, pero no tiene sesión abierta."
            )

        segundos = Decimal(
            str((fecha - sesion.inicio).total_seconds())
        )

        if segundos < 0:
            raise ValidationError(
                "La fecha de término no puede ser anterior al inicio."
            )

        duracion = segundos / Decimal("60")

        # Consumo estimado: potencia en kW × tiempo en horas.
        kwh = sesion.kwh if sesion.kwh > 0 else sesion.potencia_kw * segundos / Decimal("3600")

        sesion.fin = fecha
        sesion.duracion_minutos = duracion.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )
        sesion.kwh = kwh.quantize(
            Decimal("0.001"),
            rounding=ROUND_HALF_UP
        )

        if nuevo_estado in ("fuera_servicio", "en_reparacion"):
            sesion.interrumpida = True
            sesion.monto = Decimal("0.00")
        else:
            sesion.interrumpida = False
            sesion.monto = (kwh * sesion.tarifa_aplicada).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

        sesion.save()

    cargador.estado = nuevo_estado
    cargador.actualizado_en = fecha
    cargador.save(
        update_fields=["estado", "actualizado_en"]
    )

    registrar_cambio(
        entidad="cargador", identificador=cargador.codigo, campo="estado",
        anterior=estado_anterior, nuevo=nuevo_estado,
        usuario=usuario, origen=origen, event_id=event_id,
    )
    return cargador
