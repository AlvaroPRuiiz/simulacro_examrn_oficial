"""Bloque D - Docker (NO MODIFICAR).

Comprobaciones estaticas del Dockerfile y del .dockerignore. No construyen la
imagen: eso lo compruebas tu con docker build / docker run (ver el enunciado).
"""
import json
import re

import pytest

from citas.config import RAIZ


def instrucciones():
    """Lista de (INSTRUCCION, argumentos) del Dockerfile, sin comentarios y con las lineas unidas."""
    ruta = RAIZ / "Dockerfile"
    assert ruta.exists(), "Falta el Dockerfile en la raiz del proyecto"
    texto = re.sub(r"\\\s*\n", " ", ruta.read_text(encoding="utf-8"))
    resultado = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        instruccion, _, argumentos = linea.partition(" ")
        resultado.append((instruccion.upper(), argumentos.strip()))
    return resultado


def de_tipo(tipo):
    return [(i, a) for i, (t, a) in enumerate(instrucciones()) if t == tipo]


def fuentes(argumentos):
    """Origenes de un COPY (sin opciones --from, --chown... ni el destino)."""
    partes = [p for p in argumentos.split() if not p.startswith("--")]
    return [p.rstrip("/") or "/" for p in partes[:-1]]


def syncs():
    return [(i, a) for i, a in de_tipo("RUN") if "uv sync" in a]


def entrenamientos():
    return [i for i, a in de_tipo("RUN") if "entrenar" in a or "citas.train" in a]


# --- D1: imagen y dependencias ----------------------------------------------------------------


def test_d1_imagen_base_con_uv_y_python_312():
    froms = de_tipo("FROM")
    assert froms, "Falta FROM"
    imagen = froms[-1][1].split()[0]
    assert imagen.startswith("ghcr.io/astral-sh/uv:python3.12"), (
        "Usa la imagen de uv con Python 3.12 (ghcr.io/astral-sh/uv:python3.12-...)"
    )


def test_d1_workdir():
    assert any(a == "/app" for _, a in de_tipo("WORKDIR"))


def test_d1_copia_pyproject_y_lock_primero():
    copias = de_tipo("COPY")
    assert copias, "Falta COPY"
    primera = fuentes(copias[0][1])
    assert {"pyproject.toml", "uv.lock"} <= set(primera), (
        "El primer COPY debe copiar pyproject.toml y uv.lock (y con un destino: ./)"
    )


def test_d1_uv_sync_reproducible_y_sin_dev():
    assert syncs(), "Falta RUN uv sync"
    for _, sync in syncs():
        assert "--frozen" in sync or "--locked" in sync, f"uv sync sin --frozen/--locked: {sync}"
        assert "--no-dev" in sync, f"uv sync sin --no-dev: {sync}"


def test_d1_dependencias_antes_que_el_codigo():
    codigo = [i for i, a in de_tipo("COPY") if {".", "src", "app"} & set(fuentes(a))]
    assert codigo, "Hay que copiar el codigo"
    primer_sync = min(i for i, _ in syncs())
    assert primer_sync < min(codigo), "Instala las dependencias antes de copiar el codigo (cache de capas)"
    antes = [a for i, a in syncs() if i < min(codigo)]
    assert all("--no-install-project" in a for a in antes), (
        "El uv sync de antes de copiar el codigo necesita --no-install-project (aun no hay codigo que instalar)"
    )


def test_d1_instala_el_proyecto_despues_de_copiar_el_codigo():
    codigo = max(i for i, a in de_tipo("COPY") if {".", "src", "app"} & set(fuentes(a)))
    despues = [a for i, a in syncs() if i > codigo]
    assert despues, "Despues de copiar el codigo hay que volver a hacer uv sync para instalar el paquete citas"
    assert all("--no-install-project" not in a for a in despues)


# --- D2: modelo, secretos y usuario ----------------------------------------------------------


def test_d2_entrena_durante_la_construccion():
    assert entrenamientos(), "La imagen debe entrenar el modelo al construirse"
    ultima_copia = max(i for i, _ in de_tipo("COPY"))
    assert min(entrenamientos()) > ultima_copia, "Entrena despues de copiar todo el codigo"


def test_d2_sin_secretos():
    for tipo, argumentos in instrucciones():
        if tipo in {"ENV", "ARG"}:
            assert "API_KEY" not in argumentos, "La API key no va en la imagen: se pasa con docker run -e"
        if tipo in {"COPY", "ADD"}:
            assert ".env" not in fuentes(argumentos), "No copies .env en la imagen"


def test_d2_usuario_sin_privilegios_despues_de_entrenar():
    usuarios = de_tipo("USER")
    assert usuarios, "Falta USER"
    assert usuarios[-1][1].split(":")[0] not in {"root", "0"}
    assert usuarios[-1][0] > max(entrenamientos(), default=-1), "Cambia de usuario despues de entrenar"


def test_d2_path_del_entorno_virtual():
    entornos = " ".join(a for _, a in de_tipo("ENV"))
    assert "/app/.venv/bin" in entornos, "Anade /app/.venv/bin al PATH"


# --- D3: arranque ---------------------------------------------------------------------------


def test_d3_puerto():
    assert any(a.split()[0] == "8000" for _, a in de_tipo("EXPOSE"))


def test_d3_cmd_en_formato_exec():
    cmds = de_tipo("CMD")
    assert cmds, "Falta CMD"
    try:
        cmd = json.loads(cmds[-1][1])
    except json.JSONDecodeError:
        pytest.fail('CMD debe ir en formato exec: CMD ["...", "..."]')
    assert any(parte.endswith("uvicorn") for parte in cmd)
    assert "app.main:app" in cmd, "En este proyecto la app esta en app/main.py: app.main:app"
    assert cmd[cmd.index("--host") + 1] == "0.0.0.0"
    assert cmd[cmd.index("--port") + 1] == "8000"
    assert "--reload" not in cmd


def test_d4_dockerignore():
    ruta = RAIZ / ".dockerignore"
    assert ruta.exists(), "Falta .dockerignore"
    lineas = {linea.strip().rstrip("/") for linea in ruta.read_text(encoding="utf-8").splitlines()}
    for patron in [".venv", ".env", "models", "__pycache__", ".git"]:
        assert patron in lineas, f"Falta {patron} en .dockerignore"
