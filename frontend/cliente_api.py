"""Cliente HTTP que conecta el frontend con la API (C4).

Configuracion (entorno o .env): API_URL y API_KEY.
"""
import os
from dataclasses import dataclass, field

import httpx
from dotenv import load_dotenv

from citas.schemas import PrediccionSalida

load_dotenv()

API_URL = os.getenv("API_URL", "http://localhost:8000")
API_KEY = os.getenv("API_KEY", "")
TIMEOUT_SEGUNDOS = 5.0

# (HECHO)
ETIQUETAS = {
    "edad": "Edad",
    "especialidad": "Especialidad",
    "dias_antelacion": "Días de antelación",
    "distancia_km": "Distancia (km)",
    "recordatorio_sms": "Recordatorio por SMS",
    "citas_previas": "Citas previas",
    "faltas_previas": "Faltas previas",
}
MENSAJE_API_NO_DISPONIBLE = "No se puede conectar con el servicio de predicción."
MENSAJE_NO_AUTORIZADO = "El frontend no está autorizado a usar la API (revisar API_KEY)."
MENSAJE_MODELO_NO_DISPONIBLE = "El modelo no está disponible en este momento."
MENSAJE_ERROR_INESPERADO = "Ha ocurrido un error inesperado."


@dataclass
class Respuesta:
    """Lo que recibe app.py (HECHO)."""

    ok: bool
    prediccion: PrediccionSalida | None = None
    errores: list[str] = field(default_factory=list)


def traducir_errores(detalle: list[dict]) -> list[str]:
    """`detail` de un 422 de FastAPI -> frases con la etiqueta del formulario (HECHO)."""
    mensajes = []
    for error in detalle:
        loc = error.get("loc", [])
        etiqueta = ETIQUETAS.get(loc[1] if len(loc) > 1 else None, "Cita")
        mensajes.append(f"{etiqueta}: {error.get('msg', '').removeprefix('Value error, ')}")
    return mensajes


def crear_cliente() -> httpx.Client:
    """Cliente HTTP ya configurado para hablar con la API (HECHO)."""
    return httpx.Client(base_url=API_URL, headers={"X-API-Key": API_KEY}, timeout=TIMEOUT_SEGUNDOS)


def consultar(valores: dict, cliente: httpx.Client | None = None) -> Respuesta:
    """Pide la prediccion a la API y la traduce a una Respuesta. Nunca lanza."""
    # Si no nos pasan cliente, creamos uno y somos responsables de cerrarlo
    propio = cliente is None
    if propio:
        cliente = crear_cliente()
    try:
        respuesta = cliente.post("/v1/citas/prediccion", json=valores)
        if respuesta.status_code == 200:
            try:
                return Respuesta(ok=True, prediccion=PrediccionSalida(**respuesta.json()))
            except ValueError:
                # Un 200 que no cumple el contrato cuenta como error inesperado
                return Respuesta(ok=False, errores=[MENSAJE_ERROR_INESPERADO])
        if respuesta.status_code == 422:
            return Respuesta(ok=False, errores=traducir_errores(respuesta.json()["detail"]))
        if respuesta.status_code == 401:
            return Respuesta(ok=False, errores=[MENSAJE_NO_AUTORIZADO])
        if respuesta.status_code == 503:
            return Respuesta(ok=False, errores=[MENSAJE_MODELO_NO_DISPONIBLE])
        # Cualquier otro codigo (500, 404...) es un error inesperado
        return Respuesta(ok=False, errores=[MENSAJE_ERROR_INESPERADO])
    except httpx.RequestError:
        # La API no responde (caida, red, timeout...)
        return Respuesta(ok=False, errores=[MENSAJE_API_NO_DISPONIBLE])
    except Exception:
        # Nunca se lanza una excepcion: cualquier otra cosa es inesperada
        return Respuesta(ok=False, errores=[MENSAJE_ERROR_INESPERADO])
    finally:
        # El cliente propio se cierra pase lo que pase; el recibido no se toca
        if propio:
            cliente.close()
