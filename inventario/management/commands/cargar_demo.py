
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from inventario.models import Estacion, Cargador, Conector, Tarifa


class Command(BaseCommand):
    help = "Carga datos ficticios para demostrar ElectroRuta"

    def handle(self, *args, **options):
        comunas = [
            "Santiago", "Providencia", "Las Condes",
            "La Florida", "Maipu", "Nunoa",
            "La Cisterna", "San Miguel",
            "Puente Alto", "Quilicura"
        ]

        total_cargadores = 0

        for i, comuna in enumerate(comunas, start=1):
            estacion, _ = Estacion.objects.get_or_create(
                codigo=f"EST-{i:03d}",
                defaults={
                    "nombre": f"ElectroRuta {comuna}",
                    "direccion": f"Ubicacion simulada - {comuna}",
                    "activa": True,
                }
            )

            if not Tarifa.objects.filter(
                estacion=estacion,
                vigente_hasta__isnull=True
            ).exists():
                Tarifa.objects.create(
                    estacion=estacion,
                    precio_kwh=Decimal("236.00"),
                    vigente_desde=timezone.now()
                )

            cantidad = 2 if i % 2 == 0 else 3

            for j in range(1, cantidad + 1):
                codigo = f"CAR-{i:03d}-{j:02d}"

                cargador, _ = Cargador.objects.get_or_create(
                    codigo=codigo,
                    defaults={
                        "estacion": estacion,
                        "potencia_kw": Decimal("50.00"),
                        "estado": "disponible",
                    }
                )

                Conector.objects.get_or_create(
                    cargador=cargador,
                    codigo="CON-01",
                    defaults={"tipo": "ccs2"}
                )

                total_cargadores += 1

        self.stdout.write(self.style.SUCCESS(
            f"Datos cargados: 10 estaciones y "
            f"{total_cargadores} cargadores."
        ))
