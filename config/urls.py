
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
)
from django.contrib.auth import views as auth_views

urlpatterns = [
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
]

