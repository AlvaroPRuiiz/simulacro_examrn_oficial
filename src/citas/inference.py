"""Inferencia (B5)."""
from citas.data.features import preprocesar
from citas.model.cargador import ModeloCargado, cargar_modelo
from citas.schemas import CitaEntrada, PrediccionSalida

UMBRAL_MEDIO = 0.25
UMBRAL_ALTO = 0.50


def clasificar_riesgo(probabilidad: float) -> str:
    """Traduce la probabilidad de falta a bajo / medio / alto."""
    if probabilidad < UMBRAL_MEDIO:
        return "bajo"
    if probabilidad < UMBRAL_ALTO:
        return "medio"
    return "alto"


def _probabilidades(filas, modelo: ModeloCargado) -> list[float]:
    """Probabilidad de la clase 1 (falta) de cada fila, redondeada a 3 decimales."""
    probabilidades = []
    # predict_proba devuelve un par [prob_clase_0, prob_clase_1] por fila
    for par in modelo.pipeline.predict_proba(filas):
        probabilidades.append(round(float(par[1]), 3))
    return probabilidades


def _salida(probabilidad: float, modelo: ModeloCargado) -> PrediccionSalida:
    """Monta la respuesta: probabilidad, riesgo (con la prob. ya redondeada) y version."""
    return PrediccionSalida(
        probabilidad_falta=probabilidad,
        riesgo=clasificar_riesgo(probabilidad),
        version_modelo=modelo.version,
    )


def predecir(entrada: CitaEntrada, modelo: ModeloCargado | None = None) -> PrediccionSalida:
    """Predice el riesgo de una cita."""
    if modelo is None:
        modelo = cargar_modelo()
    # Una sola fila: [0] es esa fila y [1] la probabilidad de la clase 1 (falta), como en clase
    probabilidad = round(float(modelo.pipeline.predict_proba(preprocesar(entrada))[0][1]), 3)
    return _salida(probabilidad, modelo)


def predecir_lote(entradas: list[CitaEntrada], modelo: ModeloCargado | None = None) -> list[PrediccionSalida]:
    """Predice varias citas con una sola llamada a predict_proba."""
    if not entradas:
        return []
    if modelo is None:
        modelo = cargar_modelo()
    resultados = []
    for probabilidad in _probabilidades(preprocesar(entradas), modelo):
        resultados.append(_salida(probabilidad, modelo))
    return resultados
