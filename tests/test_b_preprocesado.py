"""Bloque B - Preprocesado (NO MODIFICAR)."""
import copy

import pandas as pd
import pytest
from pydantic import BaseModel

from citas.data.features import VARIABLES, preprocesar
from conftest import CASO_OK

SALIDA_OK = {
    "edad": 45,
    "dias_antelacion": 40,
    "distancia_km": 12.5,
    "recordatorio_sms": 1,
    "tasa_faltas": 0.25,
    "paciente_nuevo": 0,
    "cita_lejana": 1,
    "especialidad": "general",
}


class Cita(BaseModel):
    """Un modelo Pydantic cualquiera (con los campos en otro orden)."""

    faltas_previas: int
    citas_previas: int
    recordatorio_sms: bool
    distancia_km: float
    dias_antelacion: int
    especialidad: str
    edad: int


def uno(**cambios):
    return preprocesar({**CASO_OK, **cambios}).iloc[0]


# --- B3a: tipos de entrada ------------------------------------------------------------------


def test_b3_dict():
    df = preprocesar(dict(CASO_OK))
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == VARIABLES
    assert df.to_dict(orient="records") == [SALIDA_OK]


def test_b3_objeto_pydantic():
    assert preprocesar(Cita(**CASO_OK)).to_dict(orient="records") == [SALIDA_OK]


def test_b3_lista_mezclada():
    otra = {**CASO_OK, "citas_previas": 0, "faltas_previas": 0, "distancia_km": 3.0}
    df = preprocesar([Cita(**otra), CASO_OK, otra])
    assert list(df.index) == [0, 1, 2]
    assert df["distancia_km"].tolist() == [3.0, 12.5, 3.0]
    assert df["paciente_nuevo"].tolist() == [1, 0, 1]


def test_b3_dataframe_con_columnas_de_mas_e_indice_raro():
    entrada = pd.DataFrame([CASO_OK, CASO_OK], index=["x", "y"])
    entrada["id_paciente"] = [7, 8]
    df = preprocesar(entrada[list(reversed(entrada.columns))])
    assert list(df.index) == [0, 1]
    assert df.to_dict(orient="records") == [SALIDA_OK, SALIDA_OK]


@pytest.mark.parametrize("variable", list(CASO_OK))
def test_b3_falta_una_variable(variable):
    datos = {k: v for k, v in CASO_OK.items() if k != variable}
    with pytest.raises(ValueError, match=variable):
        preprocesar(datos)


@pytest.mark.parametrize("vacio", [[], pd.DataFrame()], ids=["lista", "dataframe"])
def test_b3_vacio(vacio):
    with pytest.raises(ValueError):
        preprocesar(vacio)


@pytest.mark.parametrize(
    "malo", ["cita", 3.5, None, {CASO_OK["especialidad"]}, [CASO_OK, None]],
    ids=["str", "float", "none", "set", "lista_con_none"],
)
def test_b3_tipo_no_soportado(malo):
    with pytest.raises(TypeError):
        preprocesar(malo)


def test_b3_no_modifica_la_entrada():
    datos = {**CASO_OK, "especialidad": " PEDIATRIA ", "edad": 5}
    copia = copy.deepcopy(datos)
    preprocesar(datos)
    assert datos == copia
    df = pd.DataFrame([CASO_OK], index=[9])
    original = df.copy()
    preprocesar(df)
    pd.testing.assert_frame_equal(df, original)


# --- B3b: variables -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "citas, faltas, tasa",
    [(8, 2, 0.25), (3, 1, 0.33), (3, 2, 0.67), (5, 5, 1.0), (4, 0, 0.0), (0, 0, 0.0)],
)
def test_b3_tasa_faltas(citas, faltas, tasa):
    assert uno(citas_previas=citas, faltas_previas=faltas)["tasa_faltas"] == tasa


@pytest.mark.parametrize("citas, nuevo", [(0, 1), (1, 0), (20, 0)])
def test_b3_paciente_nuevo(citas, nuevo):
    assert uno(citas_previas=citas, faltas_previas=0)["paciente_nuevo"] == nuevo


@pytest.mark.parametrize("dias, lejana", [(0, 0), (30, 0), (31, 1), (180, 1)])
def test_b3_cita_lejana(dias, lejana):
    assert uno(dias_antelacion=dias)["cita_lejana"] == lejana


@pytest.mark.parametrize("sms, esperado", [(True, 1), (False, 0)])
def test_b3_recordatorio_sms(sms, esperado):
    assert uno(recordatorio_sms=sms)["recordatorio_sms"] == esperado


@pytest.mark.parametrize("texto", [" DERMATOLOGIA ", "Dermatologia", "dermatologia"])
def test_b3_especialidad_normalizada(texto):
    assert uno(especialidad=texto)["especialidad"] == "dermatologia"


def test_b3_tipos_enteros_y_sin_nulos():
    df = preprocesar([CASO_OK, {**CASO_OK, "citas_previas": 0, "faltas_previas": 0, "recordatorio_sms": False}])
    for columna in ["recordatorio_sms", "paciente_nuevo", "cita_lejana"]:
        assert pd.api.types.is_integer_dtype(df[columna]), f"{columna} debe ser entera"
    assert df["tasa_faltas"].tolist() == [0.25, 0.0]
    assert not df.isna().any().any()


def test_b3_muchas_filas():
    n = 20_000
    df = preprocesar(pd.DataFrame([CASO_OK] * n))
    assert len(df) == n
    assert df["tasa_faltas"].eq(0.25).all()
