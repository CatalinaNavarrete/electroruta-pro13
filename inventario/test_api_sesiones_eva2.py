import json
import os
import uuid
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from .models import Cargador, Estacion, Sesion, Tarifa, RegistroAuditoria


class PruebasAPICompromisosEVA2(TestCase):
    def setUp(self):
        self.estacion = Estacion.objects.create(
            codigo="EVA2-E", nombre="Estación EVA2", direccion="Prueba"
        )
        self.cargador = Cargador.objects.create(
            codigo="EVA2-C", estacion=self.estacion, potencia_kw=Decimal("50")
        )
        Tarifa.objects.create(estacion=self.estacion, precio_kwh=Decimal("236"))
        self.clave = patch.dict(os.environ, {"ESTACION_API_KEY": "clave-eva2-prueba"})
        self.clave.start()
        self.addCleanup(self.clave.stop)
        self.mongo = patch("inventario.api_sesiones.enviar_evento_pendiente", return_value=True)
        self.mongo.start()
        self.addCleanup(self.mongo.stop)

    def enviar(self, url, datos, *, clave="clave-eva2-prueba"):
        return self.client.post(
            reverse(url), data=json.dumps(datos), content_type="application/json",
            HTTP_X_API_KEY=clave,
        )

    def test_pp06_20_kwh_por_236_es_4720(self):
        r = self.enviar("api_sesiones", {
            "codigo": "EVA2-C", "tipo": "sesion_inicio", "event_id": str(uuid.uuid4())
        })
        self.assertEqual(r.status_code, 201, r.content)
        r = self.enviar("api_sesiones", {
            "codigo": "EVA2-C", "tipo": "sesion_fin", "event_id": str(uuid.uuid4()), "kwh": 20
        })
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(Decimal(r.json()["monto"]), Decimal("4720.00"))
        self.cargador.refresh_from_db()
        self.assertEqual(self.cargador.estado, "disponible")

    def test_medicion_intermedia_y_cierre(self):
        self.enviar("api_sesiones", {
            "codigo": "EVA2-C", "tipo": "sesion_inicio", "event_id": str(uuid.uuid4())
        })
        r = self.enviar("api_mediciones", {
            "codigo": "EVA2-C", "event_id": str(uuid.uuid4()), "kwh": "4.1"
        })
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(Sesion.objects.get(cargador=self.cargador).kwh, Decimal("4.100"))

    def test_kwh_negativos_rechazados(self):
        self.enviar("api_sesiones", {
            "codigo": "EVA2-C", "tipo": "sesion_inicio", "event_id": str(uuid.uuid4())
        })
        r = self.enviar("api_sesiones", {
            "codigo": "EVA2-C", "tipo": "sesion_fin", "event_id": str(uuid.uuid4()), "kwh": -3
        })
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Sesion.objects.filter(fin__isnull=True).count(), 1)

    def test_api_exige_clave(self):
        r = self.enviar("api_sesiones", {
            "codigo": "EVA2-C", "tipo": "sesion_inicio", "event_id": str(uuid.uuid4())
        }, clave="incorrecta")
        self.assertEqual(r.status_code, 401)

    def test_no_duplicar_event_id(self):
        ident = str(uuid.uuid4())
        datos = {"codigo": "EVA2-C", "tipo": "sesion_inicio", "event_id": ident}
        self.assertEqual(self.enviar("api_sesiones", datos).status_code, 201)
        self.assertEqual(self.enviar("api_sesiones", datos).status_code, 409)
        self.assertEqual(Sesion.objects.filter(cargador=self.cargador, fin__isnull=True).count(), 1)

    def test_medicion_se_conserva_en_falla(self):
        from .servicios_sesiones import actualizar_estado_con_sesion
        self.enviar("api_sesiones", {
            "codigo": "EVA2-C", "tipo": "sesion_inicio", "event_id": str(uuid.uuid4())
        })
        self.enviar("api_mediciones", {
            "codigo": "EVA2-C", "event_id": str(uuid.uuid4()), "kwh": "4.1"
        })
        actualizar_estado_con_sesion(self.cargador.pk, "fuera_servicio")
        sesion = Sesion.objects.get(cargador=self.cargador)
        self.assertEqual(sesion.kwh, Decimal("4.100"))
        self.assertTrue(sesion.interrumpida)
        self.assertEqual(sesion.monto, 0)

    def test_fin_conserva_tarifa_original(self):
        tarifa = Tarifa.objects.get(estacion=self.estacion)
        self.enviar("api_sesiones", {
            "codigo": "EVA2-C", "tipo": "sesion_inicio", "event_id": str(uuid.uuid4())
        })
        tarifa.precio_kwh = Decimal("250")
        tarifa.save(update_fields=["precio_kwh"])
        r = self.enviar("api_sesiones", {
            "codigo": "EVA2-C", "tipo": "sesion_fin", "event_id": str(uuid.uuid4()), "kwh": "20"
        })
        self.assertEqual(Decimal(r.json()["monto"]), Decimal("4720.00"))

    def test_eventos_de_sesion_crean_cola(self):
        from .models import EventoPendienteMongo
        r = self.enviar("api_sesiones", {
            "codigo": "EVA2-C", "tipo": "sesion_inicio", "event_id": str(uuid.uuid4())
        })
        self.assertEqual(r.status_code, 201)
        self.assertEqual(EventoPendienteMongo.objects.count(), 1)
