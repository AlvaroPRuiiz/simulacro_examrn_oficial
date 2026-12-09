"""Dependencia que entrega el modelo a las rutas (C1)."""
from typing import Annotated

from fastapi import Depends, HTTPException

from citas.model.cargador import ModeloCargado, ModeloIncompatible, cargar_modelo

MENSAJE_MODELO_NO_DISPONIBLE = "Modelo no disponible"


def obtener_modelo() -> ModeloCargado:
    """Carga el modelo; si no se puede, la API responde 503."""
    try:
        return cargar_modelo()
    except (FileNotFoundError, ModeloIncompatible):
        # El detalle NO incluye el texto de la excepcion
        raise HTTPException(status_code=503, detail=MENSAJE_MODELO_NO_DISPONIBLE)


# (HECHO) Tipo para pedir el modelo en una ruta: def ruta(modelo: ModeloDep)
ModeloDep = Annotated[ModeloCargado, Depends(obtener_modelo)]
