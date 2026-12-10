
from django.db import models
from django.utils import timezone


class Estacion(models.Model):
    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    direccion = models.CharField(max_length=200)
    activa = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"

    class Meta:
        verbose_name_plural = "Estaciones"


class Cargador(models.Model):
    ESTADOS = [
        ("disponible", "Disponible"),
        ("en_uso", "En uso"),
        ("fuera_servicio", "Fuera de servicio"),
        ("en_reparacion", "En reparaciones"),
    ]

    estacion = models.ForeignKey(
        Estacion,
        on_delete=models.PROTECT,
        related_name="cargadores"
    )
    codigo = models.CharField(max_length=20, unique=True)
    potencia_kw = models.DecimalField(
        max_digits=7, decimal_places=2
    )
    estado = models.CharField(
        max_length=20,
        choices=ESTADOS,
        default="disponible"
    )
    activo = models.BooleanField(default=True)
    actualizado_en = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.codigo} - {self.get_estado_display()}"


class Conector(models.Model):
    TIPOS = [
        ("tipo_2", "Tipo 2"),
        ("ccs2", "CCS2"),
        ("chademo", "CHAdeMO"),
    ]

    cargador = models.ForeignKey(
        Cargador,
        on_delete=models.PROTECT,
        related_name="conectores"
    )
    codigo = models.CharField(max_length=20)
    tipo = models.CharField(max_length=20, choices=TIPOS)
    activo = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cargador", "codigo"],
                name="conector_unico_por_cargador"
            )
        ]

    def __str__(self):
        return f"{self.cargador.codigo} - {self.codigo}"


class Tarifa(models.Model):
    estacion = models.ForeignKey(
        Estacion,
        on_delete=models.PROTECT,
        related_name="tarifas"
    )
    precio_kwh = models.DecimalField(
        max_digits=10, decimal_places=2
    )
    vigente_desde = models.DateTimeField(default=timezone.now)
    vigente_hasta = models.DateTimeField(
        null=True, blank=True
    )

    class Meta:
        ordering = ["-vigente_desde"]
        constraints = [
            models.UniqueConstraint(
                fields=["estacion"],
                condition=models.Q(vigente_hasta__isnull=True),
                name="una_tarifa_abierta_por_estacion"
            ),
            models.CheckConstraint(
                condition=models.Q(precio_kwh__gte=0),
                name="tarifa_precio_no_negativo"
            )
        ]

    def __str__(self):
        return f"{self.estacion.codigo} - ${self.precio_kwh}/kWh"

class EventoProcesado(models.Model):
    event_id = models.UUIDField(unique=True)
    cargador = models.ForeignKey(
        Cargador,
        on_delete=models.PROTECT,
        related_name="eventos_procesados"
    )
    estado = models.CharField(
        max_length=20,
        choices=Cargador.ESTADOS
    )
    recibido_en = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return str(self.event_id)


class Incidencia(models.Model):
    ESTADOS = [
        ("pendiente", "Pendiente"),
        ("en_proceso", "En proceso"),
        ("resuelta", "Resuelta"),
    ]

    cargador = models.ForeignKey(
        Cargador,
        on_delete=models.PROTECT,
        related_name="incidencias"
    )
    descripcion = models.TextField()
    estado = models.CharField(
        max_length=20,
        choices=ESTADOS,
        default="pendiente"
    )
    creada_en = models.DateTimeField(
        auto_now_add=True
    )
    actualizada_en = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-creada_en"]

    def __str__(self):
        return f"{self.cargador.codigo} - {self.get_estado_display()}"

class Sesion(models.Model):
    cargador = models.ForeignKey(
        Cargador,
        on_delete=models.PROTECT,
        related_name="sesiones"
    )
    inicio = models.DateTimeField()
    fin = models.DateTimeField(null=True, blank=True)

    tarifa_aplicada = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    potencia_kw = models.DecimalField(
        max_digits=7,
        decimal_places=2
    )
    duracion_minutos = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    kwh = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=0
    )
    monto = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    interrumpida = models.BooleanField(default=False)

    class Meta:
        ordering = ["-inicio"]
        constraints = [
            models.UniqueConstraint(
                fields=["cargador"],
                condition=models.Q(fin__isnull=True),
                name="una_sesion_abierta_por_cargador"
            )
        ]

    def __str__(self):
        return f"{self.cargador.codigo} - {self.inicio}"

class RegistroAuditoria(models.Model):
    fecha = models.DateTimeField(auto_now_add=True, db_index=True)
    entidad = models.CharField(max_length=30, db_index=True)
    identificador = models.CharField(max_length=50, db_index=True)
    campo = models.CharField(max_length=40)
    valor_anterior = models.TextField(blank=True)
    valor_nuevo = models.TextField(blank=True)
    usuario = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="registros_auditoria"
    )
    origen = models.CharField(max_length=30, default="sistema")
    event_id = models.UUIDField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-fecha", "-pk"]

    def __str__(self):
        return f"{self.entidad} {self.identificador}: {self.campo}"

class EventoPendienteMongo(models.Model):
    """Evento confirmado en PostgreSQL y pendiente de replicar a MongoDB."""

    evento = models.OneToOneField(
        EventoProcesado, on_delete=models.PROTECT,
        related_name="envio_mongo",
    )
    payload = models.JSONField()
    creado_en = models.DateTimeField(auto_now_add=True)
    enviado_en = models.DateTimeField(null=True, blank=True)
    intentos = models.PositiveIntegerField(default=0)
    ultimo_error = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["creado_en"]

