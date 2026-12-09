"""Bloque C - Integracion del frontend con la API (NO MODIFICAR)."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

import app.dependencies as dependencias
import cliente_api
from app.main import app as api
from citas.config import RAIZ
from conftest import CABECERAS, modelo_falso

RUTA = "/v1/citas/prediccion"
RESPUESTA_OK = {"probabilidad_falta": 0.1, "riesgo": "bajo", "version_modelo": "x"}


@pytest.fixture
def con_api():
    api.dependency_overrides[dependencias.obtener_modelo] = modelo_falso
    yield TestClient(api, headers=CABECERAS)
    api.dependency_overrides.clear()


def simulado(manejador):
    """Cliente httpx que no sale a la red: cada peticion la responde `manejador`."""
    return httpx.Client(base_url="http://api", transport=httpx.MockTransport(manejador))


def test_c4_prediccion(con_api, caso_ok):
    respuesta = cliente_api.consultar(caso_ok, con_api)
    assert respuesta.ok is True
    assert respuesta.prediccion.riesgo == "medio"
    assert respuesta.errores == []


def test_c4_peticion(caso_ok):
    peticiones = []

    def manejador(peticion):
        peticiones.append((peticion.method, peticion.url.path, json.loads(peticion.content)))
        return httpx.Response(200, json=RESPUESTA_OK)

    respuesta = cliente_api.consultar(caso_ok, simulado(manejador))
    assert respuesta.ok is True
    assert isinstance(respuesta.prediccion, cliente_api.PrediccionSalida)
    assert peticiones == [("POST", RUTA, caso_ok)]


def test_c4_422_con_etiqueta(con_api, caso_ok):
    caso_ok["edad"] = 130
    respuesta = cliente_api.consultar(caso_ok, con_api)
    assert respuesta.ok is False
    assert respuesta.errores == ["Edad: Input should be less than or equal to 110"]


def test_c4_422_regla_entre_campos(con_api, caso_ok):
    caso_ok.update(especialidad="pediatria", edad=30)
    respuesta = cliente_api.consultar(caso_ok, con_api)
    assert respuesta.errores == ["Cita: Pediatria solo atiende a menores de edad"]


def test_c4_401(caso_ok):
    respuesta = cliente_api.consultar(caso_ok, TestClient(api))
    assert respuesta.ok is False
    assert respuesta.errores == [cliente_api.MENSAJE_NO_AUTORIZADO]


def test_c4_503(caso_ok, monkeypatch):
    def sin_modelo():
        raise FileNotFoundError("no hay modelo")

    monkeypatch.setattr(dependencias, "cargar_modelo", sin_modelo)
    respuesta = cliente_api.consultar(caso_ok, TestClient(api, headers=CABECERAS))
    assert respuesta.ok is False
    assert respuesta.errores == [cliente_api.MENSAJE_MODELO_NO_DISPONIBLE]


@pytest.mark.parametrize("fallo", [httpx.ConnectError, httpx.ReadTimeout])
def test_c4_api_caida(caso_ok, fallo):
    def manejador(peticion):
        raise fallo("sin respuesta", request=peticion)

    respuesta = cliente_api.consultar(caso_ok, simulado(manejador))
    assert respuesta.ok is False
    assert respuesta.errores == [cliente_api.MENSAJE_API_NO_DISPONIBLE]


@pytest.mark.parametrize(
    "respuesta_http",
    [
        httpx.Response(500, json={}),
        httpx.Response(404, json={"detail": "Not Found"}),
        httpx.Response(200, json={**RESPUESTA_OK, "riesgo": "critico"}),
        httpx.Response(200, text="no es json"),
    ],
    ids=["500", "404", "200_contrato_roto", "200_no_json"],
)
def test_c4_respuesta_inesperada(caso_ok, respuesta_http):
    respuesta = cliente_api.consultar(caso_ok, simulado(lambda p: respuesta_http))
    assert respuesta.ok is False
    assert respuesta.errores == [cliente_api.MENSAJE_ERROR_INESPERADO]


def test_c4_sin_cliente_usa_crear_cliente_y_lo_cierra(caso_ok, monkeypatch):
    creados = []

    def manejador(peticion):
        raise httpx.ConnectError("sin red", request=peticion)

    def crear():
        creados.append(simulado(manejador))
        return creados[-1]

    monkeypatch.setattr(cliente_api, "crear_cliente", crear)
    respuesta = cliente_api.consultar(caso_ok)
    assert respuesta.errores == [cliente_api.MENSAJE_API_NO_DISPONIBLE]
    assert len(creados) == 1, "Sin cliente, consultar() debe usar crear_cliente()"
    assert creados[0].is_closed, "El cliente que crea consultar() se cierra al terminar"


def test_c4_no_cierra_el_cliente_que_recibe(caso_ok):
    ajeno = simulado(lambda p: httpx.Response(200, json=RESPUESTA_OK))
    cliente_api.consultar(caso_ok, ajeno)
    assert not ajeno.is_closed


def test_c4_app_streamlit_contra_la_api(modelo_en_disco, monkeypatch):
    monkeypatch.setattr(cliente_api, "crear_cliente", lambda: TestClient(api, headers=CABECERAS))
    pagina = AppTest.from_file(str(RAIZ / "frontend" / "app.py"), default_timeout=30)
    pagina.run()
    pagina.button[0].click().run()
    assert not pagina.exception
    assert len(pagina.metric) == 1
    assert any("Modelo 1.2.0" in c.value for c in pagina.caption)
