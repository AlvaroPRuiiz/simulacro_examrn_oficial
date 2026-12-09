"""Autenticacion con la cabecera X-API-Key (C2)."""
import secrets
from typing import Annotated

from fastapi import Header, HTTPException

from app.config import obtener_api_key

MENSAJE_NO_AUTORIZADO = "API key no valida"


def verificar_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
    """Exige que X-API-Key coincida con la clave configurada en el servidor."""
    clave = obtener_api_key()

    # 401 si no hay clave en el servidor, falta la cabecera o viene vacia
    if not clave or not x_api_key:
        raise HTTPException(status_code=401, detail=MENSAJE_NO_AUTORIZADO)

    # compare_digest compara sin filtrar por tiempo si la clave es correcta;
    # se comparan bytes para que una clave con ñ u otros no-ASCII no de un 500
    if not secrets.compare_digest(x_api_key.encode("utf-8"), clave.encode("utf-8")):
        raise HTTPException(status_code=401, detail=MENSAJE_NO_AUTORIZADO)
