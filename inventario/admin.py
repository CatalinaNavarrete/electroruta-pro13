
from django.contrib import admin
from .models import Estacion, Cargador, Conector, Tarifa


@admin.register(Estacion)
class EstacionAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "direccion", "activa")
    search_fields = ("codigo", "nombre")


@admin.register(Cargador)
class CargadorAdmin(admin.ModelAdmin):
    list_display = (
        "codigo", "estacion", "potencia_kw",
        "estado", "activo"
    )
    list_filter = ("estado", "activo", "estacion")


@admin.register(Conector)
class ConectorAdmin(admin.ModelAdmin):
    list_display = ("codigo", "cargador", "tipo", "activo")


@admin.register(Tarifa)
class TarifaAdmin(admin.ModelAdmin):
    list_display = (
        "estacion", "precio_kwh",
        "vigente_desde", "vigente_hasta"
    )
