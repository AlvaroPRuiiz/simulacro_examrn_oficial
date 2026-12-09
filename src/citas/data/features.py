"""Variables del modelo y preprocesado (B3)."""
import pandas as pd
from pydantic import BaseModel

# (HECHO) Lo que llega de cada cita, antes de preprocesar
VARIABLES_ENTRADA = [
    "edad",
    "especialidad",
    "dias_antelacion",
    "distancia_km",
    "recordatorio_sms",
    "citas_previas",
    "faltas_previas",
]

# (HECHO) Variables con las que se entrena el modelo, en este orden
NUMERICAS = [
    "edad",
    "dias_antelacion",
    "distancia_km",
    "recordatorio_sms",
    "tasa_faltas",
    "paciente_nuevo",
    "cita_lejana",
]
CATEGORICAS = ["especialidad"]
VARIABLES = NUMERICAS + CATEGORICAS

DIAS_CITA_LEJANA = 30


def _a_filas(datos) -> list[dict]:
    """Convierte cualquier entrada soportada en una lista de diccionarios."""
    if isinstance(datos, pd.DataFrame):
        if datos.empty:
            raise ValueError("El DataFrame de entrada esta vacio")
        # to_dict("records") da una lista de diccionarios, uno por fila
        return datos.to_dict(orient="records")
    if isinstance(datos, BaseModel):
        return [datos.model_dump()]
    if isinstance(datos, dict):
        # dict(datos) crea una copia: el objeto recibido no se modifica
        return [dict(datos)]
    if isinstance(datos, list):
        if not datos:
            raise ValueError("La lista de citas esta vacia")
        filas = []
        for elemento in datos:
            if isinstance(elemento, BaseModel):
                filas.append(elemento.model_dump())
            elif isinstance(elemento, dict):
                filas.append(dict(elemento))
            else:
                raise TypeError(f"Elemento no soportado en la lista: {type(elemento).__name__}")
        return filas
    raise TypeError(f"Tipo de entrada no soportado: {type(datos).__name__}")


def preprocesar(datos) -> pd.DataFrame:
    """Convierte una o varias citas en bruto en el DataFrame del modelo."""
    bruto = pd.DataFrame(_a_filas(datos))

    # Comprueba que no falte ninguna variable de entrada
    faltantes = []
    for variable in VARIABLES_ENTRADA:
        if variable not in bruto.columns:
            faltantes.append(variable)
    if faltantes:
        raise ValueError(f"Faltan variables de entrada: {', '.join(faltantes)}")

    # Se queda solo con las columnas de entrada y copia (no toca el original)
    df = bruto[VARIABLES_ENTRADA].copy()

    # Las operaciones con df["columna"] se aplican a todas las filas a la vez,
    # por eso funciona rapido con decenas de miles de citas
    df["especialidad"] = df["especialidad"].astype(str).str.strip().str.lower()
    df["recordatorio_sms"] = df["recordatorio_sms"].astype(int)

    # tasa_faltas: faltas / citas previas (0.0 si nunca ha tenido citas)
    con_historial = df["citas_previas"] > 0
    df["tasa_faltas"] = (df["faltas_previas"] / df["citas_previas"].where(con_historial)).fillna(0.0).round(2)
    df["paciente_nuevo"] = (~con_historial).astype(int)
    df["cita_lejana"] = (df["dias_antelacion"] > DIAS_CITA_LEJANA).astype(int)

    # Devuelve exactamente las columnas de VARIABLES, en orden, con indice 0, 1, 2...
    return df[VARIABLES].reset_index(drop=True)
