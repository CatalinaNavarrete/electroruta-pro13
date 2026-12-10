from django import forms
from .models import Incidencia


class IncidenciaForm(forms.ModelForm):
    class Meta:
        model = Incidencia
        fields = ["cargador", "descripcion"]

        widgets = {
            "descripcion": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Describe la falla detectada",
                }
            ),
        }

        labels = {
            "cargador": "Cargador afectado",
            "descripcion": "Descripción de la incidencia",
        }
        
class EstadoIncidenciaForm(forms.ModelForm):
    class Meta:
        model = Incidencia
        fields = ["estado"]

        labels = {
            "estado": "Estado de la incidencia",
        }