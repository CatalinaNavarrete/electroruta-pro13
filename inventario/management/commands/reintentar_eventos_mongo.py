from django.core.management.base import BaseCommand

from inventario.cola_mongo import enviar_evento_pendiente
from inventario.models import EventoPendienteMongo


class Command(BaseCommand):
    help = "Reintenta el envío a MongoDB de eventos guardados en PostgreSQL."

    def add_arguments(self, parser):
        parser.add_argument("--limite", type=int, default=100)

    def handle(self, *args, **options):
        limite = options["limite"]
        if limite < 1:
            self.stderr.write("El límite debe ser mayor que cero.")
            return
        eventos = list(
            EventoPendienteMongo.objects.filter(enviado_en__isnull=True)
            .order_by("creado_en", "pk")
            .values_list("evento__event_id", flat=True)[:limite]
        )
        enviados = sum(bool(enviar_evento_pendiente(event_id)) for event_id in eventos)
        self.stdout.write(
            f"Procesados: {len(eventos)}; enviados: {enviados}; "
            f"pendientes: {len(eventos) - enviados}"
        )
