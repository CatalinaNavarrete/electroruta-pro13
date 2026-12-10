
from django.contrib import admin
from .models import Estacion, Cargador, Conector, Tarifa, Incidencia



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

@admin.register(Incidencia)
class IncidenciaAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "cargador",
        "estado",
        "creada_en",
        "actualizada_en",
    )
    list_filter = ("estado", "creada_en")
    search_fields = ("cargador__codigo", "descripcion")
    readonly_fields = ("creada_en", "actualizada_en")