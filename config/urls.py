
from django.contrib import admin
from django.urls import path
from inventario.views import (
    disponibilidad,
    api_cargadores,
    panel_estados,
    cambiar_estado,
)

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
]

