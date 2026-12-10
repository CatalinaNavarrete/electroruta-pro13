from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.views.decorators.http import require_GET
from .models import RegistroAuditoria


def registrar_cambio(*, entidad, identificador, campo, anterior, nuevo, usuario=None,
                    origen="sistema", event_id=None):
    """Registrar un cambio real. Debe llamarse dentro de la transacción del cambio."""
    if str(anterior) == str(nuevo):
        return None
    if usuario is not None and not getattr(usuario, "is_authenticated", False):
        usuario = None
    return RegistroAuditoria.objects.create(
        entidad=entidad, identificador=str(identificador), campo=campo,
        valor_anterior=str(anterior or ""), valor_nuevo=str(nuevo or ""),
        usuario=usuario, origen=origen, event_id=event_id,
    )


@login_required
@require_GET
def panel_auditoria(request):
    if not (request.user.is_superuser or request.user.groups.filter(name="Administrador").exists()):
        raise PermissionDenied
    registros = RegistroAuditoria.objects.select_related("usuario").order_by("-fecha", "-pk")
    entidad = request.GET.get("entidad", "")
    if entidad in ("cargador", "incidencia", "tarifa"):
        registros = registros.filter(entidad=entidad)
    else:
        entidad = ""
    identificador = request.GET.get("identificador", "").strip()[:50]
    if identificador:
        registros = registros.filter(identificador__icontains=identificador)
    from django.core.paginator import Paginator
    pagina = Paginator(registros, 50).get_page(request.GET.get("pagina"))
    return render(request, "inventario/panel_auditoria.html", {
        "pagina": pagina, "entidad": entidad, "identificador": identificador,
    })
