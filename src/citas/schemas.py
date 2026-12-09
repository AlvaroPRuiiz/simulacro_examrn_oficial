"""Contratos de entrada y salida (B1 y B2)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EDAD_MAYORIA = 18
MAX_LOTE = 100

ESPECIALIDADES = ("general", "pediatria", "dermatologia", "traumatologia")


class CitaEntrada(BaseModel):
    """Datos de una cita."""

    # extra="forbid": no se admiten campos que no esten en la tabla del enunciado
    model_config = ConfigDict(extra="forbid")

    edad: int = Field(ge=0, le=110)
    especialidad: str
    dias_antelacion: int = Field(ge=0, le=180)
    distancia_km: float = Field(ge=0, le=200)
    recordatorio_sms: bool
    citas_previas: int = Field(ge=0, le=200)
    faltas_previas: int = Field(ge=0, le=200)

    @field_validator("especialidad")
    @classmethod
    def normalizar_especialidad(cls, valor: str) -> str:
        # Se aceptan mayusculas y espacios alrededor: " GENERAL " -> "general"
        limpia = valor.strip().lower()
        if limpia not in ESPECIALIDADES:
            raise ValueError(f"Especialidad desconocida: {valor!r}")
        return limpia

    @model_validator(mode="after")
    def reglas_entre_campos(self):
        # Reglas que miran varios campos a la vez, con el objeto ya construido
        if self.faltas_previas > self.citas_previas:
            raise ValueError("Las faltas previas no pueden superar las citas previas")
        if self.especialidad == "pediatria" and self.edad >= EDAD_MAYORIA:
            raise ValueError("Pediatria solo atiende a menores de edad")
        return self


class LoteEntrada(BaseModel):
    """Varias citas a la vez."""

    model_config = ConfigDict(extra="forbid")

    citas: list[CitaEntrada] = Field(min_length=1, max_length=MAX_LOTE)


class PrediccionSalida(BaseModel):
    """Respuesta del modelo para una cita."""

    probabilidad_falta: float = Field(ge=0, le=1)
    riesgo: Literal["bajo", "medio", "alto"]
    version_modelo: str


class LoteSalida(BaseModel):
    """Respuesta para un lote."""

    resultados: list[PrediccionSalida]
    total: int
    riesgo_alto: int
