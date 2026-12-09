
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from inventario.models import Estacion, Cargador, Conector, Tarifa

administrador, _ = Group.objects.get_or_create(
    name="Administrador"
)
tecnico, _ = Group.objects.get_or_create(
    name="Técnico"
)

administrador.permissions.clear()
tecnico.permissions.clear()

# El administrador tiene los permisos del inventario.
for modelo in [Estacion, Cargador, Conector, Tarifa]:
    tipo = ContentType.objects.get_for_model(modelo)

    permisos = Permission.objects.filter(content_type=tipo)
    administrador.permissions.add(*permisos)

# El técnico puede consultar, pero no modificar
# directamente los registros del inventario.
for modelo in [Estacion, Cargador, Conector, Tarifa]:
    tipo = ContentType.objects.get_for_model(modelo)

    permiso = Permission.objects.get(
        content_type=tipo,
        codename=f"view_{modelo._meta.model_name}"
    )
    tecnico.permissions.add(permiso)

print("Grupos Administrador y Técnico configurados.")
