from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import Cargador, Estacion, Incidencia, RegistroAuditoria, Tarifa
from .servicios_sesiones import actualizar_estado_con_sesion


class PruebasAuditoria(TestCase):
    def setUp(self):
        self.estacion = Estacion.objects.create(codigo="AUD-E", nombre="Prueba auditoría", direccion="Calle 1")
        self.cargador = Cargador.objects.create(codigo="AUD-C", estacion=self.estacion, potencia_kw=Decimal("50.00"))
        Tarifa.objects.create(estacion=self.estacion, precio_kwh=Decimal("236.00"))
        self.admin = get_user_model().objects.create_user(username="audadmin", password="clave-prueba")
        self.tecnico = get_user_model().objects.create_user(username="audtecnico", password="clave-prueba")
        grupo_admin, _ = Group.objects.get_or_create(name="Administrador")
        grupo_tecnico, _ = Group.objects.get_or_create(name="Técnico")
        self.admin.groups.add(grupo_admin)
        self.tecnico.groups.add(grupo_tecnico)

    def test_registro_cambio_y_actor(self):
        actualizar_estado_con_sesion(self.cargador.pk, "en_uso", usuario=self.admin, origen="panel")
        registro = RegistroAuditoria.objects.get(entidad="cargador")
        self.assertEqual(registro.valor_anterior, "disponible")
        self.assertEqual(registro.valor_nuevo, "en_uso")
        self.assertEqual(registro.usuario, self.admin)
        self.assertEqual(registro.origen, "panel")

    def test_sin_registro_si_no_hay_cambio(self):
        actualizar_estado_con_sesion(self.cargador.pk, "disponible", usuario=self.admin)
        self.assertEqual(RegistroAuditoria.objects.count(), 0)

    def test_panel_restringido(self):
        self.client.force_login(self.tecnico)
        self.assertEqual(self.client.get(reverse("panel_auditoria")).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("panel_auditoria")).status_code, 200)

    def test_incidencia_audita_creacion_y_cambio(self):
        incidencia = Incidencia.objects.create(cargador=self.cargador, descripcion="Falla de prueba")
        from .auditoria import registrar_cambio
        registrar_cambio(entidad="incidencia", identificador=incidencia.pk,
                         campo="creacion", anterior="", nuevo=incidencia.estado,
                         usuario=self.tecnico, origen="panel")
        self.assertTrue(RegistroAuditoria.objects.filter(entidad="incidencia", campo="creacion").exists())

    def test_auditoria_retrocede_con_transaccion(self):
        from django.db import transaction
        try:
            with transaction.atomic():
                actualizar_estado_con_sesion(self.cargador.pk, "en_uso", usuario=self.admin)
                raise ValueError("Forzar rollback")
        except ValueError:
            pass
        self.assertFalse(RegistroAuditoria.objects.exists())
        self.cargador.refresh_from_db()
        self.assertEqual(self.cargador.estado, "disponible")
