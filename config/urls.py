
from django.contrib import admin
from django.urls import path
from inventario.views import disponibilidad, api_cargadores

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", disponibilidad, name="disponibilidad"),
    path("api/cargadores/", api_cargadores, name="api_cargadores"),
]

