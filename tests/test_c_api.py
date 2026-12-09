"""Bloque C - API FastAPI (NO MODIFICAR)."""
import pytest
from fastapi.testclient import TestClient

import app.dependencies as dependencias
from app.main import app
from citas.model.cargador import ModeloIncompatible
from citas.schemas import MAX_LOTE
from conftest import CABECERAS, CLAVE_TEST, ModeloFalso, cargado

cliente = TestClient(app, headers=CABECERAS)
anonimo = TestClient(app)

PREDICCION = "/v1/citas/prediccion"
LOTE = "/v1/citas/prediccion/lote"
RUTAS = [PREDICCION, LOTE]


def cuerpo(ruta, caso):
    return {"citas": [caso]} if ruta == LOTE else caso


def usar_modelo(probabilidad):
    app.dependency_overrides[dependencias.obtener_modelo] = lambda: cargado(ModeloFalso(probabilidad))


@pytest.fixture
def con_modelo_falso():
    usar_modelo(0.4)
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def modelo_prohibido():
    def no_debe_llamarse():
        raise AssertionError("Sin API key valida no se debe cargar el modelo")

    app.dependency_overrides[dependencias.obtener_modelo] = no_debe_llamarse
    yield
    app.dependency_overrides.clear()


def test_c0_health_publico():
    assert anonimo.get("/health").json() == {"status": "ok"}


# --- C1: 503 si no hay modelo -------------------------------------------------------------


@pytest.mark.parametrize(
    "error",
    [FileNotFoundError("/srv/secreto/modelo.joblib"), ModeloIncompatible("columnas internas")],
    ids=["no_existe", "incompatible"],
)
@pytest.mark.parametrize("ruta", RUTAS)
def test_c1_503_si_no_hay_modelo(monkeypatch, caso_ok, error, ruta):
    def sin_modelo():
        raise error

    monkeypatch.setattr(dependencias, "cargar_modelo", sin_modelo)
    respuesta = cliente.post(ruta, json=cuerpo(ruta, caso_ok))
    assert respuesta.status_code == 503
    assert respuesta.json() == {"detail": "Modelo no disponible"}


def test_c1_obtener_modelo_real(modelo_en_disco):
    assert dependencias.obtener_modelo().version == "1.2.0"


# --- C2: API key --------------------------------------------------------------------------


@pytest.mark.parametrize("ruta", RUTAS)
@pytest.mark.parametrize(
    "cabeceras",
    [{}, {"X-API-Key": "otra-clave"}, {"X-API-Key": ""}, {"Authorization": f"Bearer {CLAVE_TEST}"}],
    ids=["sin", "mala", "vacia", "otra_cabecera"],
)
def test_c2_401(modelo_prohibido, caso_ok, ruta, cabeceras):
    respuesta = anonimo.post(ruta, json=cuerpo(ruta, caso_ok), headers=cabeceras)
    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "API key no valida"}


def test_c2_clave_correcta(con_modelo_falso, caso_ok):
    respuesta = anonimo.post(PREDICCION, json=caso_ok, headers={"X-API-Key": CLAVE_TEST})
    assert respuesta.status_code == 200


def test_c2_sin_api_key_configurada(monkeypatch, modelo_prohibido, caso_ok):
    monkeypatch.delenv("API_KEY", raising=False)
    assert cliente.post(PREDICCION, json=caso_ok).status_code == 401


def test_c2_clave_con_caracteres_no_ascii(monkeypatch, modelo_prohibido, caso_ok):
    monkeypatch.setenv("API_KEY", "año-2026")
    respuesta = anonimo.post(PREDICCION, json=caso_ok, headers={"X-API-Key": "ano-2026"})
    assert respuesta.status_code == 401


# --- C3: rutas ------------------------------------------------------------------------------


def test_c3_prediccion_ok(con_modelo_falso, caso_ok):
    respuesta = cliente.post(PREDICCION, json=caso_ok)
    assert respuesta.status_code == 200
    assert respuesta.json() == {"probabilidad_falta": 0.4, "riesgo": "medio", "version_modelo": "test"}


def test_c3_prediccion_con_el_modelo_real(modelo_en_disco, caso_ok):
    respuesta = cliente.post(PREDICCION, json=caso_ok)
    assert respuesta.status_code == 200
    assert respuesta.json()["version_modelo"] == "1.2.0"


@pytest.mark.parametrize("probabilidad, riesgo_alto", [(0.1, 0), (0.3, 0), (0.5, 3), (0.9, 3)])
def test_c3_lote_ok(caso_ok, probabilidad, riesgo_alto):
    usar_modelo(probabilidad)
    try:
        respuesta = cliente.post(LOTE, json={"citas": [caso_ok] * 3})
    finally:
        app.dependency_overrides.clear()
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert set(datos) == {"resultados", "total", "riesgo_alto"}
    assert datos["total"] == 3
    assert datos["riesgo_alto"] == riesgo_alto
    assert [r["probabilidad_falta"] for r in datos["resultados"]] == [probabilidad] * 3


def test_c3_lote_con_el_modelo_real(modelo_en_disco, caso_ok):
    arriesgada = {**caso_ok, "dias_antelacion": 170, "distancia_km": 60.0, "recordatorio_sms": False,
                  "citas_previas": 6, "faltas_previas": 5}
    respuesta = cliente.post(LOTE, json={"citas": [caso_ok, arriesgada]})
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["total"] == 2
    assert datos["riesgo_alto"] == 1
    assert datos["resultados"][1]["riesgo"] == "alto"


@pytest.mark.parametrize("n", [0, MAX_LOTE + 1])
def test_c3_lote_tamano_422(con_modelo_falso, caso_ok, n):
    assert cliente.post(LOTE, json={"citas": [caso_ok] * n}).status_code == 422


def test_c3_lote_con_una_cita_invalida_422(con_modelo_falso, caso_ok):
    respuesta = cliente.post(LOTE, json={"citas": [caso_ok, {**caso_ok, "especialidad": "cardiologia"}]})
    assert respuesta.status_code == 422
    assert respuesta.json()["detail"][0]["loc"][-3:] == ["citas", 1, "especialidad"]


@pytest.mark.parametrize(
    "cambio, campo",
    [({"edad": -1}, "edad"), ({"telefono": "600"}, "telefono"), ({"distancia_km": "lejos"}, "distancia_km")],
)
def test_c3_422_por_campo(con_modelo_falso, caso_ok, cambio, campo):
    caso_ok.update(cambio)
    respuesta = cliente.post(PREDICCION, json=caso_ok)
    assert respuesta.status_code == 422
    assert campo in respuesta.json()["detail"][0]["loc"]


def test_c3_422_regla_entre_campos(con_modelo_falso, caso_ok):
    caso_ok.update(citas_previas=1, faltas_previas=2)
    respuesta = cliente.post(PREDICCION, json=caso_ok)
    assert respuesta.status_code == 422
    assert "no pueden superar" in respuesta.json()["detail"][0]["msg"]


def test_c3_rutas_viejas_no_existen(con_modelo_falso, caso_ok):
    assert cliente.post("/citas/prediccion", json=caso_ok).status_code == 404
    assert cliente.post("/predict", json=caso_ok).status_code == 404


def test_c3_openapi():
    rutas = anonimo.get("/openapi.json").json()["paths"]
    operaciones = {PREDICCION: rutas[PREDICCION]["post"], LOTE: rutas[LOTE]["post"]}
    for ruta, operacion in operaciones.items():
        assert operacion["tags"] == ["citas"], ruta
        assert "401" in operacion["responses"], ruta
        assert "503" in operacion["responses"], ruta
    esquema = lambda op, clave: op[clave]["content"]["application/json"]["schema"]["$ref"]  # noqa: E731
    assert esquema(operaciones[PREDICCION], "requestBody").endswith("/CitaEntrada")
    assert esquema(operaciones[PREDICCION]["responses"], "200").endswith("/PrediccionSalida")
    assert esquema(operaciones[LOTE], "requestBody").endswith("/LoteEntrada")
    assert esquema(operaciones[LOTE]["responses"], "200").endswith("/LoteSalida")
