"""Bloque B - Contratos Pydantic (NO MODIFICAR)."""
import pytest
from pydantic import ValidationError

from citas.schemas import MAX_LOTE, CitaEntrada, LoteEntrada, LoteSalida, PrediccionSalida

# --- B1: CitaEntrada ------------------------------------------------------------------------


def test_b1_cita_valida(caso_ok):
    cita = CitaEntrada(**caso_ok)
    assert cita.model_dump() == caso_ok


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("edad", -1),
        ("edad", 111),
        ("dias_antelacion", -1),
        ("dias_antelacion", 181),
        ("distancia_km", -0.1),
        ("distancia_km", 200.5),
        ("citas_previas", -1),
        ("citas_previas", 201),
        ("faltas_previas", -1),
    ],
)
def test_b1_fuera_de_rango(caso_ok, campo, valor):
    caso_ok[campo] = valor
    with pytest.raises(ValidationError) as error:
        CitaEntrada(**caso_ok)
    assert error.value.errors()[0]["loc"] == (campo,)


@pytest.mark.parametrize(
    "limite",
    [
        {"edad": 0, "especialidad": "pediatria"},
        {"edad": 110},
        {"dias_antelacion": 0},
        {"dias_antelacion": 180},
        {"distancia_km": 0},
        {"distancia_km": 200},
        {"citas_previas": 200, "faltas_previas": 200},
        {"citas_previas": 0, "faltas_previas": 0},
    ],
)
def test_b1_limites_validos(caso_ok, limite):
    caso_ok.update(limite)
    CitaEntrada(**caso_ok)


@pytest.mark.parametrize("campo", ["edad", "especialidad", "recordatorio_sms", "faltas_previas"])
def test_b1_campo_obligatorio(caso_ok, campo):
    del caso_ok[campo]
    with pytest.raises(ValidationError) as error:
        CitaEntrada(**caso_ok)
    assert error.value.errors()[0]["loc"] == (campo,)


def test_b1_campo_inventado(caso_ok):
    caso_ok["telefono"] = "600000000"
    with pytest.raises(ValidationError, match="telefono"):
        CitaEntrada(**caso_ok)


@pytest.mark.parametrize("texto", [" DERMATOLOGIA ", "Traumatologia", "general"])
def test_b1_especialidad_normalizada(caso_ok, texto):
    caso_ok["especialidad"] = texto
    assert CitaEntrada(**caso_ok).especialidad == texto.strip().lower()


@pytest.mark.parametrize("texto", ["cardiologia", "", None])
def test_b1_especialidad_desconocida(caso_ok, texto):
    caso_ok["especialidad"] = texto
    with pytest.raises(ValidationError) as error:
        CitaEntrada(**caso_ok)
    assert error.value.errors()[0]["loc"] == ("especialidad",)


def test_b1_mas_faltas_que_citas(caso_ok):
    caso_ok.update(citas_previas=3, faltas_previas=4)
    with pytest.raises(ValidationError, match="Las faltas previas no pueden superar las citas previas"):
        CitaEntrada(**caso_ok)


def test_b1_tantas_faltas_como_citas(caso_ok):
    caso_ok.update(citas_previas=3, faltas_previas=3)
    CitaEntrada(**caso_ok)


@pytest.mark.parametrize("edad", [18, 60])
def test_b1_pediatria_con_adulto(caso_ok, edad):
    caso_ok.update(especialidad=" Pediatria ", edad=edad)
    with pytest.raises(ValidationError, match="Pediatria solo atiende a menores de edad"):
        CitaEntrada(**caso_ok)


@pytest.mark.parametrize("especialidad, edad", [("pediatria", 17), ("general", 18), ("dermatologia", 5)])
def test_b1_edades_validas_por_especialidad(caso_ok, especialidad, edad):
    caso_ok.update(especialidad=especialidad, edad=edad)
    CitaEntrada(**caso_ok)


# --- B2: lotes y salida ---------------------------------------------------------------------


def test_b2_lote_valido(caso_ok):
    lote = LoteEntrada(citas=[caso_ok, {**caso_ok, "especialidad": "TRAUMATOLOGIA"}])
    assert [c.especialidad for c in lote.citas] == ["general", "traumatologia"]
    assert isinstance(lote.citas[0], CitaEntrada)


@pytest.mark.parametrize("n", [0, MAX_LOTE + 1])
def test_b2_lote_tamano(caso_ok, n):
    with pytest.raises(ValidationError):
        LoteEntrada(citas=[caso_ok] * n)


def test_b2_lote_maximo(caso_ok):
    LoteEntrada(citas=[caso_ok] * MAX_LOTE)


def test_b2_lote_con_una_cita_invalida(caso_ok):
    with pytest.raises(ValidationError) as error:
        LoteEntrada(citas=[caso_ok, {**caso_ok, "edad": -3}])
    assert error.value.errors()[0]["loc"] == ("citas", 1, "edad")


def test_b2_lote_campo_inventado(caso_ok):
    with pytest.raises(ValidationError):
        LoteEntrada(citas=[caso_ok], urgente=True)


def salida(**cambios):
    return {"probabilidad_falta": 0.4, "riesgo": "medio", "version_modelo": "1.2.0", **cambios}


def test_b2_salida_valida():
    assert PrediccionSalida(**salida()).model_dump() == salida()


@pytest.mark.parametrize(
    "cambios",
    [
        {"probabilidad_falta": -0.01},
        {"probabilidad_falta": 1.01},
        {"riesgo": "critico"},
        {"version_modelo": None},
    ],
)
def test_b2_salida_invalida(cambios):
    with pytest.raises(ValidationError):
        PrediccionSalida(**salida(**cambios))


def test_b2_lote_salida():
    resultado = PrediccionSalida(**salida())
    lote = LoteSalida(resultados=[resultado, resultado], total=2, riesgo_alto=0)
    assert lote.model_dump() == {"resultados": [salida(), salida()], "total": 2, "riesgo_alto": 0}


def test_b2_lote_salida_vacia():
    assert LoteSalida(resultados=[], total=0, riesgo_alto=0).resultados == []
