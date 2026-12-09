FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

# Primero solo las dependencias: esta capa se reutiliza si no cambian
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Despues el codigo; el proyecto tambien es un paquete y hay que instalarlo
COPY . .
RUN uv sync --frozen --no-dev

# El modelo se entrena durante la construccion de la imagen
RUN uv run --no-sync entrenar

# Usuario sin privilegios para ejecutar la API
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
