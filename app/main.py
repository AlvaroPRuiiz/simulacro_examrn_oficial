"""Punto de entrada de la API (HECHO).

Arranque, desde la raiz del proyecto:  uv run uvicorn app.main:app --reload
"""
from fastapi import FastAPI

from app.routers import citas, health

app = FastAPI(
    title="API de riesgo de falta a citas",
    description="Predice si un paciente faltara a su cita (datos sinteticos).",
    version="1.2.0",
)

app.include_router(health.router)
app.include_router(citas.router)
