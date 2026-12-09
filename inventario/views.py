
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


from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from django.utils import timezone
from .models import Cargador


def puede_cambiar_estado(usuario):
    return (
        usuario.is_superuser
        or usuario.groups.filter(
            name__in=["Administrador", "Técnico"]
        ).exists()
    )


@login_required
def panel_estados(request):
    if not puede_cambiar_estado(request.user):
        raise PermissionDenied

    cargadores = Cargador.objects.filter(
        activo=True,
        estacion__activa=True
    ).select_related("estacion").order_by("codigo")

    return render(
        request,
        "inventario/panel_estados.html",
        {
            "cargadores": cargadores,
            "estados": Cargador.ESTADOS,
        }
    )


@login_required
@require_POST
def cambiar_estado(request, cargador_id):
    if not puede_cambiar_estado(request.user):
        raise PermissionDenied

    cargador = get_object_or_404(
        Cargador,
        pk=cargador_id,
        activo=True,
        estacion__activa=True
    )

    nuevo_estado = request.POST.get("estado")

    estados_validos = [
        codigo for codigo, nombre in Cargador.ESTADOS
    ]

    if nuevo_estado not in estados_validos:
        raise PermissionDenied("Estado no permitido")

    Cargador.objects.filter(pk=cargador.pk).update(
        estado=nuevo_estado,
        actualizado_en=timezone.now()
    )

    return redirect("panel_estados")


from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from .models import Estacion, Cargador, Tarifa


@login_required
def panel_inventario(request):
    usuario = request.user

    if not usuario.has_perms([
        "inventario.view_estacion",
        "inventario.view_cargador",
        "inventario.view_tarifa",
    ]):
        raise PermissionDenied

    estaciones = Estacion.objects.all().order_by(
        "codigo"
    ).prefetch_related("cargadores", "tarifas")

    datos = []

    for estacion in estaciones:
        tarifa = next(
            (
                t for t in estacion.tarifas.all()
                if t.vigente_hasta is None
            ),
            None
        )

        datos.append({
            "estacion": estacion,
            "cargadores": list(estacion.cargadores.all()),
            "tarifa": tarifa,
        })

    puede_administrar = usuario.has_perm(
        "inventario.change_estacion"
    ) and usuario.has_perm(
        "inventario.change_tarifa"
    )

    return render(
        request,
        "inventario/panel_inventario.html",
        {
            "datos": datos,
            "puede_administrar": puede_administrar,
        }
    )

