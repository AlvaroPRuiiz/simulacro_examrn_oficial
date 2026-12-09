"""Carga del modelo (B4)."""
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib

from citas.config import RUTA_MODELO, VERSION_MODELO
from citas.data.features import VARIABLES

CLAVES_PAYLOAD = {"pipeline", "columnas", "version"}


class ModeloIncompatible(ValueError):
    """El fichero existe pero no corresponde con el codigo actual (HECHO)."""


@dataclass(frozen=True)
class ModeloCargado:
    """Modelo listo para predecir (HECHO)."""

    pipeline: Any
    version: str


# Cache sencilla: un diccionario ruta -> modelo ya cargado
_cache: dict[Path, "ModeloCargado"] = {}


def cargar_modelo(ruta: Path = RUTA_MODELO) -> ModeloCargado:
    """Carga el modelo de disco una sola vez por ruta y lo reutiliza."""
    ruta = Path(ruta)
    if ruta in _cache:
        return _cache[ruta]
    if not ruta.exists():
        raise FileNotFoundError(f"No existe {ruta}: entrena primero el modelo con `uv run entrenar`")

    payload = joblib.load(ruta)

    # El fichero tiene que ser un diccionario con exactamente las claves de CLAVES_PAYLOAD
    if not isinstance(payload, dict) or set(payload) != CLAVES_PAYLOAD:
        raise ModeloIncompatible("El fichero no es un payload de modelo valido")
    if list(payload["columnas"]) != list(VARIABLES):
        raise ModeloIncompatible("Las columnas del modelo no coinciden con VARIABLES")
    if payload["version"] != VERSION_MODELO:
        raise ModeloIncompatible(f"Version {payload['version']} distinta de {VERSION_MODELO}")

    modelo = ModeloCargado(pipeline=payload["pipeline"], version=payload["version"])
    _cache[ruta] = modelo
    return modelo
