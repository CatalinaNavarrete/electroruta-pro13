
from django.shortcuts import render
from django.http import JsonResponse
from .models import Estacion, Cargador


def disponibilidad(request):
    return render(request, "inventario/disponibilidad.html")


def api_cargadores(request):
    estaciones = Estacion.objects.filter(
        activa=True
    ).prefetch_related("cargadores").order_by("codigo")

    resultado = []

    for estacion in estaciones:
        cargadores = [
            {
                "codigo": cargador.codigo,
                "potencia_kw": float(cargador.potencia_kw),
                "estado": cargador.estado,
                "actualizado_en": cargador.actualizado_en.isoformat(),
            }
            for cargador in estacion.cargadores.all()
            if cargador.activo
        ]

        resultado.append({
            "codigo": estacion.codigo,
            "nombre": estacion.nombre,
            "direccion": estacion.direccion,
            "cargadores": cargadores,
        })

    return JsonResponse({"estaciones": resultado})
