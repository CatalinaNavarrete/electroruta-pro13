
import time
import os
import uuid
import random
import requests

from dotenv import load_dotenv

load_dotenv()

API_URL = "http://127.0.0.1:8000/api/estado/"
API_KEY = os.getenv("ESTACION_API_KEY")

ESTADOS = [
    "disponible",
    "en_uso",
    "fuera_servicio",
    "en_reparacion",
]

def enviar_evento():
    evento = {
        "event_id": str(uuid.uuid4()),
        "codigo": "CAR-001-01",
        "estado": random.choice(ESTADOS),
    }

    respuesta = requests.post(
        API_URL,
        json=evento,
        headers={"X-API-Key": API_KEY},
        timeout=10,
    )

    print("Evento enviado:", evento)
    print("Respuesta API:", respuesta.status_code)
    print(respuesta.text)


if __name__ == "__main__":
    print("Simulador ElectroRuta iniciado")
    print("Enviando un evento cada 30 segundos...")
    print("Presiona Ctrl + C para detenerlo.\n")

    try:
        while True:
            try:
                enviar_evento()
            except requests.RequestException as error:
                print("Error de conexión con la API:", error)

            time.sleep(30)

    except KeyboardInterrupt:
        print("\nSimulador detenido.")
