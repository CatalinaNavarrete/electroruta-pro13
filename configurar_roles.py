
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from inventario.models import Estacion, Cargador, Conector, Tarifa, Incidencia, Sesion

administrador, _ = Group.objects.get_or_create(
    name="Administrador"
)
tecnico, _ = Group.objects.get_or_create(
    name="Técnico"
)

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

# Administrador: todos los permisos de incidencias.
tipo_incidencia = ContentType.objects.get_for_model(Incidencia)

permisos_admin = Permission.objects.filter(
    content_type=tipo_incidencia
)
administrador.permissions.add(*permisos_admin)

# Técnico: consultar, registrar y actualizar incidencias.
permisos_tecnico = Permission.objects.filter(
    content_type=tipo_incidencia,
    codename__in=[
        "view_incidencia",
        "add_incidencia",
        "change_incidencia",
    ]
)
tecnico.permissions.add(*permisos_tecnico)
print("Grupos Administrador y Técnico configurados.")


## PERMISOS C05: dashboard solo para Administrador
tipo_sesion = ContentType.objects.get_for_model(Sesion)
permisos_sesion_admin = Permission.objects.filter(content_type=tipo_sesion)
administrador.permissions.add(*permisos_sesion_admin)
