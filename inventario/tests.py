
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from .models import Estacion, Cargador, Tarifa, Sesion
from .servicios_sesiones import actualizar_estado_con_sesion


class PruebasSesiones(TestCase):

    def setUp(self):
        self.estacion = Estacion.objects.create(
            codigo="EST-TEST",
            nombre="Estacion de prueba",
            direccion="Direccion de prueba"
        )

        self.cargador = Cargador.objects.create(
            estacion=self.estacion,
            codigo="CAR-TEST",
            potencia_kw=Decimal("50.00"),
            estado="disponible"
        )

        self.tarifa = Tarifa.objects.create(
            estacion=self.estacion,
            precio_kwh=Decimal("236.00")
        )

        self.fin = timezone.now()
        self.inicio = self.fin - timedelta(minutes=30)

    def test_calculo_costo(self):
        actualizar_estado_con_sesion(
            self.cargador.pk, "en_uso", fecha=self.inicio
        )
        actualizar_estado_con_sesion(
            self.cargador.pk, "disponible", fecha=self.fin
        )

        sesion = Sesion.objects.get(cargador=self.cargador)

        self.assertEqual(sesion.duracion_minutos, Decimal("30.00"))
        self.assertEqual(sesion.kwh, Decimal("25.000"))
        self.assertEqual(sesion.monto, Decimal("5900.00"))
        self.assertFalse(sesion.interrumpida)

    def test_cobro_cero_por_falla(self):
        actualizar_estado_con_sesion(
            self.cargador.pk, "en_uso", fecha=self.inicio
        )
        actualizar_estado_con_sesion(
            self.cargador.pk, "fuera_servicio", fecha=self.fin
        )

        sesion = Sesion.objects.get(cargador=self.cargador)

        self.assertEqual(sesion.monto, Decimal("0.00"))
        self.assertTrue(sesion.interrumpida)

    def test_conserva_tarifa_original(self):
        actualizar_estado_con_sesion(
            self.cargador.pk, "en_uso", fecha=self.inicio
        )

        self.tarifa.precio_kwh = Decimal("300.00")
        self.tarifa.save(update_fields=["precio_kwh"])

        actualizar_estado_con_sesion(
            self.cargador.pk, "disponible", fecha=self.fin
        )

        sesion = Sesion.objects.get(cargador=self.cargador)

        self.assertEqual(
            sesion.tarifa_aplicada,
            Decimal("236.00")
        )
        self.assertEqual(sesion.monto, Decimal("5900.00"))

    def test_no_duplica_sesion(self):
        actualizar_estado_con_sesion(
            self.cargador.pk, "en_uso", fecha=self.inicio
        )
        actualizar_estado_con_sesion(
            self.cargador.pk, "en_uso", fecha=self.inicio
        )

        self.assertEqual(
            Sesion.objects.filter(
                cargador=self.cargador,
                fin__isnull=True
            ).count(),
            1
        )
