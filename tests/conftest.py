"""Fixtures comunes (NO MODIFICAR)."""
from dataclasses import dataclass

import pytest

from citas.config import RUTA_MODELO
from citas.data.features import VARIABLES
from citas.model.cargador import ModeloCargado

CLAVE_TEST = "clave-de-test"
CABECERAS = {"X-API-Key": CLAVE_TEST}

# Tal y como llega en JSON
CASO_OK = {
    "edad": 45,
    "especialidad": "general",
    "dias_antelacion": 40,
    "distancia_km": 12.5,
    "recordatorio_sms": True,
    "citas_previas": 8,
    "faltas_previas": 2,
}


@pytest.fixture(autouse=True)
def api_key_de_test(monkeypatch):
    """Todos los tests se ejecutan con API_KEY=clave-de-test, haya o no un .env."""
    monkeypatch.setenv("API_KEY", CLAVE_TEST)


@pytest.fixture(scope="session")
def modelo_en_disco():
    """Los tests NO entrenan: usan el modelo que haya en models/."""
    if not RUTA_MODELO.exists():
        pytest.fail(f"No existe {RUTA_MODELO}: ejecuta uv run entrenar")
    return RUTA_MODELO


@pytest.fixture
def caso_ok():
    return dict(CASO_OK)


@dataclass
class ModeloFalso:
    """Doble de prueba: siempre la misma probabilidad. Cuenta las llamadas."""

    probabilidad: float
    llamadas: int = 0

    def predict_proba(self, filas):
        self.llamadas += 1
        return [[1 - self.probabilidad, self.probabilidad] for _ in range(len(filas))]


@dataclass
class ModeloPorDistancia:
    """Doble de prueba: probabilidad = distancia_km / 100. Comprueba las columnas."""

    llamadas: int = 0

    def predict_proba(self, filas):
        self.llamadas += 1
        assert list(filas.columns) == VARIABLES, "Las filas no tienen las columnas de VARIABLES"
        return [[1 - d / 100, d / 100] for d in filas["distancia_km"]]


def cargado(modelo, version="test") -> ModeloCargado:
    return ModeloCargado(pipeline=modelo, version=version)


def modelo_falso(probabilidad: float = 0.4) -> ModeloCargado:
    return cargado(ModeloFalso(probabilidad))
