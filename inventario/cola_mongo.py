"""Cola transaccional (outbox) para eventos de estaciones enviados a MongoDB."""
import logging
from datetime import datetime

from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import EventoPendienteMongo
from .mongo import obtener_coleccion_eventos

logger = logging.getLogger(__name__)


def enviar_evento_pendiente(event_id):
    """Intenta publicar un evento; devuelve True si quedó confirmado en PostgreSQL.

    Reintentar es seguro: el mismo event_id identifica siempre un único
    documento de MongoDB (índice único + $setOnInsert).
    """
    pendiente = EventoPendienteMongo.objects.filter(
        evento__event_id=event_id, enviado_en__isnull=True
    ).first()
    if pendiente is None:
        return True

    datos = dict(pendiente.payload)
    fecha = datos.get("fecha")
    if isinstance(fecha, str):
        fecha = parse_datetime(fecha)
    if not isinstance(fecha, datetime):
        logger.error("Evento %s tiene una fecha inválida", event_id)
        return False
    datos["fecha"] = fecha

    try:
        coleccion = obtener_coleccion_eventos()
        # Asegura unicidad real incluso si varios procesos reintentan a la vez.
        coleccion.create_index("event_id", unique=True)
        coleccion.update_one(
            {"event_id": datos["event_id"]},
            {"$setOnInsert": datos},
            upsert=True,
        )
    except Exception as error:
        EventoPendienteMongo.objects.filter(
            pk=pendiente.pk, enviado_en__isnull=True
        ).update(
            intentos=pendiente.intentos + 1,
            ultimo_error=str(error)[:500],
        )
        logger.warning("MongoDB no disponible para evento %s: %s", event_id, error)
        return False

    EventoPendienteMongo.objects.filter(pk=pendiente.pk).update(
        enviado_en=timezone.now(),
        intentos=pendiente.intentos + 1,
        ultimo_error="",
    )
    return True
