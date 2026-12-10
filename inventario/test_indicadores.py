from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Cargador, Estacion, Sesion, Tarifa


class IndicadoresTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin_c05", password="prueba_interna")
        grupo = Group.objects.create(name="Administrador")
        self.admin.groups.add(grupo)
        permiso = Permission.objects.get(
            content_type=ContentType.objects.get_for_model(Sesion), codename="view_sesion"
        )
        grupo.permissions.add(permiso)
        self.otro = User.objects.create_user("tecnico_c05", password="prueba_interna")
        self.estacion = Estacion.objects.create(codigo="E-C05", nombre="Estación C05", direccion="Prueba")
        self.cargador = Cargador.objects.create(
            estacion=self.estacion, codigo="C-C05", potencia_kw=Decimal("50"), estado="disponible"
        )
        Tarifa.objects.create(estacion=self.estacion, precio_kwh=Decimal("236"))
        self.url = reverse("panel_indicadores")

    def test_requiere_login(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_requiere_administrador_y_permiso(self):
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_sin_sesiones(self):
        self.client.force_login(self.admin)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["total_sesiones"], 0)
        self.assertEqual(r.context["total_kwh"], Decimal("0"))
        self.assertEqual(r.context["disponibles"], 1)

    def test_indicadores_y_utilizacion(self):
        fin = timezone.now() - timedelta(minutes=2)
        Sesion.objects.create(
            cargador=self.cargador, inicio=fin-timedelta(minutes=30), fin=fin,
            tarifa_aplicada=Decimal("236"), potencia_kw=Decimal("50"),
            duracion_minutos=Decimal("30"), kwh=Decimal("25"), monto=Decimal("5900")
        )
        self.client.force_login(self.admin)
        r = self.client.get(self.url)
        self.assertEqual(r.context["total_sesiones"], 1)
        self.assertEqual(r.context["total_kwh"], Decimal("25"))
        self.assertEqual(r.context["total_monto"], Decimal("5900"))
        self.assertGreater(r.context["ranking"][0]["utilizacion"], Decimal("0"))

    def test_rango_invalido(self):
        self.client.force_login(self.admin)
        r = self.client.get(self.url, {"periodo":"personalizado", "desde":"2026-12-11", "hasta":"2026-12-10"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context["error"])
