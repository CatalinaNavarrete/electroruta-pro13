from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.utils import timezone

from .models import Estacion, Sesion


def _inicio_dia(fecha):
    return timezone.make_aware(datetime.combine(fecha, time.min), timezone.get_current_timezone())


@login_required
def panel_indicadores(request):
    # Tanto el rol como el permiso se comprueban en el servidor.
    es_admin = request.user.is_superuser or request.user.groups.filter(name="Administrador").exists()
    if not es_admin or not request.user.has_perm("inventario.view_sesion"):
        raise PermissionDenied

    hoy = timezone.localdate()
    periodo = request.GET.get("periodo", "7")
    error = None

    if periodo == "personalizado":
        try:
            inicio_dia = datetime.strptime(request.GET.get("desde", ""), "%Y-%m-%d").date()
            fin_dia = datetime.strptime(request.GET.get("hasta", ""), "%Y-%m-%d").date()
            if inicio_dia > fin_dia:
                raise ValueError("rango inverso")
        except ValueError:
            error = "Ingrese fechas válidas: la fecha inicial no puede superar la final."
            inicio_dia = hoy - timedelta(days=6)
            fin_dia = hoy
            periodo = "7"
    elif periodo in ("7", "30"):
        inicio_dia = hoy - timedelta(days=int(periodo) - 1)
        fin_dia = hoy
    else:
        error = "Período no válido."
        inicio_dia = hoy - timedelta(days=6)
        fin_dia = hoy
        periodo = "7"

    desde = _inicio_dia(inicio_dia)
    hasta = _inicio_dia(fin_dia + timedelta(days=1))  # límite exclusivo
    ahora = timezone.now()
    fin_observacion = min(ahora, hasta)
    minutos_periodo = max(Decimal("0"), Decimal(str((fin_observacion - desde).total_seconds())) / Decimal("60"))

    estaciones = list(
        Estacion.objects.filter(activa=True)
        .prefetch_related("cargadores")
        .order_by("codigo")
    )
    resumen = {}
    total_cargadores = disponibles = 0
    for estacion in estaciones:
        cargadores = [c for c in estacion.cargadores.all() if c.activo]
        activos = len(cargadores)
        libres = sum(c.estado == "disponible" for c in cargadores)
        total_cargadores += activos
        disponibles += libres
        resumen[estacion.pk] = {
            "codigo": estacion.codigo,
            "nombre": estacion.nombre,
            "cargadores": activos,
            "disponibles": libres,
            "sesiones": 0,
            "kwh": Decimal("0"),
            "monto": Decimal("0"),
            "minutos_ocupados": Decimal("0"),
        }

    # Contador de sesiones y consumo: sesiones finalizadas dentro del rango.
    # Utilización: tiempo de ocupación que se solapa con el período, incluidas sesiones abiertas.
    sesiones = Sesion.objects.filter(inicio__lt=hasta).filter(
        fin__isnull=True
    ) | Sesion.objects.filter(inicio__lt=hasta, fin__gte=desde)
    sesiones = sesiones.select_related("cargador__estacion").distinct()
    total_sesiones = 0
    total_kwh = Decimal("0")
    total_monto = Decimal("0")
    for sesion in sesiones:
        datos = resumen.get(sesion.cargador.estacion_id)
        if datos is None or not sesion.cargador.activo:
            continue
        if sesion.fin is not None and desde <= sesion.fin < hasta:
            datos["sesiones"] += 1
            datos["kwh"] += sesion.kwh
            datos["monto"] += sesion.monto
            total_sesiones += 1
            total_kwh += sesion.kwh
            total_monto += sesion.monto
        fin_sesion = sesion.fin or ahora
        inicio_solape = max(sesion.inicio, desde)
        fin_solape = min(fin_sesion, fin_observacion)
        if fin_solape > inicio_solape:
            datos["minutos_ocupados"] += Decimal(str((fin_solape - inicio_solape).total_seconds())) / Decimal("60")

    filas = []
    for datos in resumen.values():
        capacidad = Decimal(datos["cargadores"]) * minutos_periodo
        datos["utilizacion"] = (
            min(Decimal("100"), datos["minutos_ocupados"] * Decimal("100") / capacidad)
            if capacidad > 0 else None
        )
        filas.append(datos)
    ranking = sorted(filas, key=lambda d: (-d["sesiones"], -d["kwh"], d["codigo"]))
    disponibilidad = Decimal("100") * disponibles / total_cargadores if total_cargadores else None

    return render(request, "inventario/panel_indicadores.html", {
        "periodo": periodo,
        "desde": inicio_dia.isoformat(),
        "hasta": fin_dia.isoformat(),
        "error": error,
        "total_sesiones": total_sesiones,
        "total_kwh": total_kwh,
        "total_monto": total_monto,
        "total_cargadores": total_cargadores,
        "disponibles": disponibles,
        "disponibilidad": disponibilidad,
        "ranking": ranking,
        "sin_sesiones": total_sesiones == 0,
    })
