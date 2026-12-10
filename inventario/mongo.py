
import os
from functools import lru_cache

from pymongo import MongoClient


@lru_cache(maxsize=1)
def obtener_coleccion_eventos():
    uri = os.getenv("MONGO_URI")

    if not uri:
        raise ValueError("MONGO_URI no está configurada")

    cliente = MongoClient(
        uri,
        serverSelectionTimeoutMS=5000
    )

    base_datos = cliente["electroruta"]
    return base_datos["eventos_estacion"]
