
from inventario.api_sesiones import api_sesiones, api_mediciones
from inventario.auditoria import panel_auditoria
from django.contrib import admin
from django.urls import path
from inventario.views import (
    disponibilidad,
    api_cargadores,
    panel_estados,
    cambiar_estado,
    panel_inventario,
    api_cambiar_estado,
    api_historial_cargador,
    panel_incidencias,
    actualizar_estado_incidencia,
)
from inventario.indicadores import panel_indicadores
from django.contrib.auth import views as auth_views

urlpatterns = [
    path(
        "accounts/logout/",
        auth_views.LogoutView.as_view(next_page="/accounts/login/"),
        name="logout",
    ),

    path("api/sesiones/", api_sesiones, name="api_sesiones"),
    path("api/mediciones/", api_mediciones, name="api_mediciones"),
    path("panel/auditoria/", panel_auditoria, name="panel_auditoria"),
    path("panel/indicadores/", panel_indicadores, name="panel_indicadores"),
    path("admin/", admin.site.urls),
    path("", disponibilidad, name="disponibilidad"),
    path("api/cargadores/", api_cargadores, name="api_cargadores"),
    path(
    "panel/estados/",
    panel_estados,
    name="panel_estados"
    ),
    path(
    "panel/cargadores/<int:cargador_id>/estado/",
    cambiar_estado,
    name="cambiar_estado"
    ),
    path(
    "accounts/login/",
    auth_views.LoginView.as_view(
        template_name="inventario/login.html"
    ),
    name="login"
    ),
    path("panel/inventario/", panel_inventario, name="panel_inventario"),
    path("api/estado/", api_cambiar_estado, name="api_cambiar_estado"),
    path(
    "api/historial/<str:codigo>/",
    api_historial_cargador,
    name="api_historial_cargador",
    ),
    path(
    "panel/incidencias/",
    panel_incidencias,
    name="panel_incidencias",
),
    path(
    "panel/incidencias/<int:incidencia_id>/estado/",
    actualizar_estado_incidencia,
    name="actualizar_estado_incidencia",
),
]

