"""Bloque A - Proyecto y entorno (NO MODIFICAR)."""
import tomllib

from citas.config import RAIZ
from conftest import CLAVE_TEST


def pyproject():
    with open(RAIZ / "pyproject.toml", "rb") as fichero:
        return tomllib.load(fichero)


def nombres(lista):
    return " ".join(lista)


def test_a1_dependencias_que_faltan():
    dependencias = nombres(pyproject()["project"]["dependencies"])
    for paquete in ["fastapi", "uvicorn", "python-dotenv"]:
        assert paquete in dependencias, f"Falta {paquete}"


def test_a1_herramientas_de_desarrollo():
    datos = pyproject()
    principales = nombres(datos["project"]["dependencies"])
    desarrollo = nombres(datos["dependency-groups"]["dev"])
    for herramienta in ["pytest", "ruff"]:
        assert herramienta not in principales, f"{herramienta} no es dependencia del proyecto"
        assert herramienta in desarrollo, f"Falta {herramienta} en el grupo dev"


def test_a1_comando_entrenar():
    assert pyproject()["project"]["scripts"].get("entrenar") == "citas.train:main"


def test_a1_lock_actualizado():
    with open(RAIZ / "uv.lock", "rb") as fichero:
        lock = tomllib.load(fichero)
    [proyecto] = [p for p in lock["package"] if p["name"] == "citas"]
    directas = {d["name"] for d in proyecto.get("dependencies", [])}
    desarrollo = {d["name"] for d in proyecto.get("dev-dependencies", {}).get("dev", [])}
    assert {"uvicorn", "python-dotenv"} <= directas, "uv.lock no esta actualizado: usa uv para anadir dependencias"
    assert {"pytest", "ruff"} <= desarrollo and not {"pytest", "ruff"} & directas


def test_a2_gitignore():
    lineas = [linea.strip() for linea in (RAIZ / ".gitignore").read_text(encoding="utf-8").splitlines()]
    for patron in [".venv", "models/", ".env"]:
        assert patron in lineas, f"Falta {patron} en .gitignore"


def test_a2_env_example():
    contenido = (RAIZ / ".env.example").read_text(encoding="utf-8")
    for variable in ["API_KEY=", "API_URL=", "MODEL_PATH="]:
        assert variable in contenido, f"Falta {variable} en .env.example"
    assert CLAVE_TEST not in contenido
