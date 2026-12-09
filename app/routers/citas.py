"""Rutas /v1/citas/... (C3)."""
from fastapi import APIRouter, Depends

from app.dependencies import MENSAJE_MODELO_NO_DISPONIBLE, ModeloDep
from app.security import MENSAJE_NO_AUTORIZADO, verificar_api_key
from citas.inference import predecir, predecir_lote
from citas.schemas import CitaEntrada, LoteEntrada, LoteSalida, PrediccionSalida

# Documentan 401 y 503 en /docs
RESPUESTAS = {
    401: {"description": MENSAJE_NO_AUTORIZADO},
    503: {"description": MENSAJE_MODELO_NO_DISPONIBLE},
}

router = APIRouter(
    prefix="/v1/citas",
    tags=["citas"],
    # Todas las rutas de este router exigen la API key;
    # al ser una dependencia del router, sin clave valida el modelo ni se carga
    dependencies=[Depends(verificar_api_key)],
)


@router.post("/prediccion", response_model=PrediccionSalida, responses=RESPUESTAS)
def prediccion(cita: CitaEntrada, modelo: ModeloDep) -> PrediccionSalida:
    """Probabilidad de que el paciente falte a una cita."""
    return predecir(cita, modelo)


@router.post("/prediccion/lote", response_model=LoteSalida, responses=RESPUESTAS)
def prediccion_lote(lote: LoteEntrada, modelo: ModeloDep) -> LoteSalida:
    """Prediccion para varias citas, con el resumen del lote."""
    resultados = predecir_lote(lote.citas, modelo)

    # Cuenta cuantas citas salen con riesgo alto
    riesgo_alto = 0
    for resultado in resultados:
        if resultado.riesgo == "alto":
            riesgo_alto += 1

    return LoteSalida(
        resultados=resultados,
        total=len(resultados),
        riesgo_alto=riesgo_alto,
    )
