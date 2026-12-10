import json
import os
import uuid
from unittest.mock import patch

from django.core.management import call_command
from django.test import RequestFactory, TestCase
from django.utils import timezone

from inventario.cola_mongo import enviar_evento_pendiente
from inventario.models import Cargador, Estacion, EventoPendienteMongo, Tarifa
from inventario.views import api_cambiar_estado


class PruebasRecuperacionMongo(TestCase):
    def setUp(self):
        estacion = Estacion.objects.create(
            codigo="COLA-EST", nombre="Estación prueba", direccion="Prueba 1"
        )
        self.cargador = Cargador.objects.create(
            estacion=estacion, codigo="COLA-CAR", potencia_kw="50.00"
        )
        Tarifa.objects.create(estacion=estacion, precio_kwh="236.00")
        self.factory = RequestFactory()

    def enviar_api(self, event_id, estado="en_uso"):
        solicitud = self.factory.post(
            "/api/estado/",
            data=json.dumps({
                "event_id": str(event_id), "codigo": self.cargador.codigo,
                "estado": estado,
            }),
            content_type="application/json",
            HTTP_X_API_KEY="clave-prueba",
        )
        with patch.dict(os.environ, {"ESTACION_API_KEY": "clave-prueba"}):
            return api_cambiar_estado(solicitud)

    @patch("inventario.cola_mongo.obtener_coleccion_eventos")
    def test_falla_mongo_guarda_pendiente_sin_perder_cambio(self, coleccion):
        coleccion.return_value.update_one.side_effect = RuntimeError("Sin conexión")
        evento = uuid.uuid4()
        respuesta = self.enviar_api(evento)
        self.assertEqual(respuesta.status_code, 200)
        self.cargador.refresh_from_db()
        self.assertEqual(self.cargador.estado, "en_uso")
        pendiente = EventoPendienteMongo.objects.get(evento__event_id=evento)
        self.assertIsNone(pendiente.enviado_en)
        self.assertEqual(pendiente.intentos, 1)
        self.assertEqual(pendiente.payload["estado"], "en_uso")

    @patch("inventario.cola_mongo.obtener_coleccion_eventos")
    def test_reintento_marca_enviado(self, coleccion):
        coleccion.return_value.update_one.side_effect = RuntimeError("Sin conexión")
        evento = uuid.uuid4()
        self.enviar_api(evento)
        coleccion.return_value.update_one.side_effect = None
        self.assertTrue(enviar_evento_pendiente(evento))
        pendiente = EventoPendienteMongo.objects.get(evento__event_id=evento)
        self.assertIsNotNone(pendiente.enviado_en)
        self.assertEqual(pendiente.intentos, 2)
        self.assertEqual(pendiente.ultimo_error, "")
        self.assertEqual(coleccion.return_value.update_one.call_args.kwargs["upsert"], True)

    @patch("inventario.cola_mongo.obtener_coleccion_eventos")
    def test_respuesta_api_contiene_estado_actualizado(self, coleccion):
        respuesta = self.enviar_api(uuid.uuid4())
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(json.loads(respuesta.content)["estado"], "en_uso")

    @patch("inventario.cola_mongo.obtener_coleccion_eventos")
    def test_evento_duplicado_no_crea_dos_pendientes(self, coleccion):
        evento = uuid.uuid4()
        primera = self.enviar_api(evento)
        segunda = self.enviar_api(evento)
        self.assertEqual(primera.status_code, 200)
        self.assertEqual(segunda.status_code, 409)
        self.assertEqual(EventoPendienteMongo.objects.filter(evento__event_id=evento).count(), 1)

    @patch("inventario.cola_mongo.obtener_coleccion_eventos")
    def test_comando_recupera_pendientes(self, coleccion):
        coleccion.return_value.update_one.side_effect = RuntimeError("Sin conexión")
        evento = uuid.uuid4()
        self.enviar_api(evento)
        coleccion.return_value.update_one.side_effect = None
        call_command("reintentar_eventos_mongo", limite=10, verbosity=0)
        self.assertIsNotNone(
            EventoPendienteMongo.objects.get(evento__event_id=evento).enviado_en
        )
