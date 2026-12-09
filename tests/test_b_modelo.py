"""Bloque B - Carga del modelo e inferencia (NO MODIFICAR)."""
import joblib
import pytest

from citas import inference
from citas.config import VERSION_MODELO
from citas.data.features import VARIABLES
from citas.model import cargador
from citas.schemas import CitaEntrada, PrediccionSalida
from conftest import CASO_OK, ModeloFalso, ModeloPorDistancia, cargado, modelo_falso

CITA_FIABLE = {**CASO_OK, "dias_antelacion": 2, "distancia_km": 1.0, "citas_previas": 20, "faltas_previas": 0}
CITA_ARRIESGADA = {
    "edad": 25,
    "especialidad": "dermatologia",
    "dias_antelacion": 170,
    "distancia_km": 60.0,
    "recordatorio_sms": False,
    "citas_previas": 6,
    "faltas_previas": 5,
}


def payload(**cambios):
    return {"pipeline": "pipeline", "columnas": list(VARIABLES), "version": VERSION_MODELO, **cambios}


# --- B4: cargar_modelo --------------------------------------------------------------------


def test_b4_carga_el_modelo_de_disco(modelo_en_disco):
    modelo = cargador.cargar_modelo()
    assert isinstance(modelo, cargador.ModeloCargado)
    assert hasattr(modelo.pipeline, "predict_proba")
    assert modelo.version == VERSION_MODELO
    assert list(modelo.pipeline.feature_names_in_) == VARIABLES


def test_b4_se_carga_una_sola_vez(modelo_en_disco):
    assert cargador.cargar_modelo() is cargador.cargar_modelo()


def test_b4_fichero_inexistente(tmp_path):
    with pytest.raises(FileNotFoundError, match="uv run entrenar"):
        cargador.cargar_modelo(tmp_path / "no_existe.joblib")


def test_b4_payload_correcto(tmp_path):
    ruta = tmp_path / "modelo.joblib"
    joblib.dump(payload(), ruta)
    assert cargador.cargar_modelo(ruta) == cargador.ModeloCargado(pipeline="pipeline", version=VERSION_MODELO)


@pytest.mark.parametrize(
    "contenido",
    [
        "no es un dict",
        ["pipeline", "columnas", "version"],
        {"pipeline": "pipeline", "version": VERSION_MODELO},
        payload(extra=1),
        payload(columnas=list(reversed(VARIABLES))),
        payload(columnas=VARIABLES[:-1]),
        payload(version="1.1.0"),
        payload(version="2.0.0"),
    ],
    ids=[
        "no_es_dict", "lista", "faltan_columnas", "clave_de_mas", "columnas_desordenadas",
        "falta_una_columna", "version_antigua", "version_nueva",
    ],
)
def test_b4_payload_incompatible(tmp_path, contenido):
    ruta = tmp_path / "modelo.joblib"
    joblib.dump(contenido, ruta)
    with pytest.raises(cargador.ModeloIncompatible):
        cargador.cargar_modelo(ruta)


# --- B5: inferencia -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "probabilidad, riesgo",
    [(0.0, "bajo"), (0.249, "bajo"), (0.25, "medio"), (0.499, "medio"), (0.5, "alto"), (1.0, "alto")],
)
def test_b5_clasificar_riesgo(probabilidad, riesgo):
    assert inference.clasificar_riesgo(probabilidad) == riesgo


def test_b5_predecir_con_modelo_inyectado():
    resultado = inference.predecir(CitaEntrada(**CASO_OK), modelo_falso(0.4))
    assert isinstance(resultado, PrediccionSalida)
    assert resultado.model_dump() == {"probabilidad_falta": 0.4, "riesgo": "medio", "version_modelo": "test"}


def test_b5_predecir_redondea_a_3_decimales():
    resultado = inference.predecir(CitaEntrada(**CASO_OK), modelo_falso(0.4996))
    assert resultado.probabilidad_falta == 0.5
    assert resultado.riesgo == "alto"


def test_b5_predecir_preprocesa_la_cita():
    resultado = inference.predecir(CitaEntrada(**CASO_OK), cargado(ModeloPorDistancia()))
    assert resultado.probabilidad_falta == 0.125


def test_b5_predecir_lote_en_orden_y_con_una_sola_llamada():
    falso = ModeloPorDistancia()
    entradas = [CitaEntrada(**{**CASO_OK, "distancia_km": d}) for d in (12.5, 60.0, 30.0)]
    resultados = inference.predecir_lote(entradas, cargado(falso))
    assert [r.probabilidad_falta for r in resultados] == [0.125, 0.6, 0.3]
    assert [r.riesgo for r in resultados] == ["bajo", "alto", "medio"]
    assert falso.llamadas == 1, "predecir_lote debe llamar a predict_proba una sola vez"


def test_b5_predecir_lote_vacio_no_llama_al_modelo():
    falso = ModeloFalso(0.5)
    assert inference.predecir_lote([], cargado(falso)) == []
    assert falso.llamadas == 0


def test_b5_predecir_con_el_modelo_real(modelo_en_disco):
    fiable = inference.predecir(CitaEntrada(**CITA_FIABLE))
    arriesgada = inference.predecir(CitaEntrada(**CITA_ARRIESGADA))
    assert fiable.version_modelo == VERSION_MODELO
    assert arriesgada.probabilidad_falta > fiable.probabilidad_falta
    assert (fiable.riesgo, arriesgada.riesgo) == ("bajo", "alto")


def test_b5_lote_real_coincide_con_uno_a_uno(modelo_en_disco):
    entradas = [CitaEntrada(**CITA_FIABLE), CitaEntrada(**CITA_ARRIESGADA)]
    assert inference.predecir_lote(entradas) == [inference.predecir(e) for e in entradas]
