"""Entrenamiento del modelo con datos SINTETICOS (HECHO). Uso: uv run entrenar

Guarda en RUTA_MODELO un unico joblib con un diccionario (payload):
    {"pipeline": Pipeline, "columnas": [...], "version": "1.2.0"}
"""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from citas.config import RUTA_MODELO, SEMILLA, VERSION_MODELO
from citas.data.features import CATEGORICAS, NUMERICAS, VARIABLES, preprocesar

ESPECIALIDADES = ["general", "pediatria", "dermatologia", "traumatologia", " General ", "PEDIATRIA"]


def generar_datos(n: int = 6000, semilla: int = SEMILLA) -> tuple[pd.DataFrame, np.ndarray]:
    """Citas en bruto inventadas, tal y como vendrian de un CSV."""
    rng = np.random.default_rng(semilla)
    especialidad = rng.choice(ESPECIALIDADES, n, p=[0.35, 0.2, 0.2, 0.17, 0.05, 0.03])
    limpia = np.char.strip(np.char.lower(especialidad.astype(str)))
    edad = np.where(limpia == "pediatria", rng.integers(0, 18, n), rng.integers(18, 95, n))
    antelacion = rng.integers(0, 181, n)
    distancia = rng.exponential(8, n).clip(0, 200).round(1)
    sms = rng.random(n) < 0.6
    citas_previas = rng.poisson(4, n).clip(0, 200)
    faltas_previas = rng.binomial(citas_previas, 0.15)
    tasa = np.where(citas_previas > 0, faltas_previas / np.maximum(citas_previas, 1), 0)
    z = (
        -2.0
        + 0.015 * antelacion
        + 0.03 * distancia
        - 0.9 * sms
        + 3.0 * tasa
        + 0.5 * (citas_previas == 0)
        - 0.01 * (edad - 40)
        + 0.4 * (limpia == "dermatologia")
    )
    falta = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)
    datos = pd.DataFrame(
        {
            "edad": edad,
            "especialidad": especialidad,
            "dias_antelacion": antelacion,
            "distancia_km": distancia,
            "recordatorio_sms": sms,
            "citas_previas": citas_previas,
            "faltas_previas": faltas_previas,
        }
    )
    return datos, falta


def entrenar():
    datos, y = generar_datos()
    X = preprocesar(datos)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=SEMILLA, stratify=y
    )
    pipeline = Pipeline(
        [
            (
                "preprocesado",
                ColumnTransformer(
                    [
                        ("num", StandardScaler(), NUMERICAS),
                        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAS),
                    ]
                ),
            ),
            ("clasificador", LogisticRegression(max_iter=1000)),
        ]
    )
    pipeline.fit(X_train, y_train)
    auc = roc_auc_score(y_test, pipeline.predict_proba(X_test)[:, 1])
    return pipeline, {"auc": round(auc, 4)}


def guardar(pipeline, ruta=RUTA_MODELO) -> Path:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": pipeline, "columnas": list(VARIABLES), "version": VERSION_MODELO}, ruta)
    return ruta


def main():
    pipeline, metricas = entrenar()
    print("Metricas:", metricas)
    print("Modelo guardado en", guardar(pipeline))


if __name__ == "__main__":
    main()
