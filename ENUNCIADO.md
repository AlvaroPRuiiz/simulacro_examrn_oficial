# Simulacro de examen 4: ¿faltará el paciente a su cita?

Operación de Modelos (MUIAAp) · Comillas ICAI

Duración: **2 horas y 30 minutos**, individual. Puedes consultar la
documentación oficial (uv, Pydantic, pandas, FastAPI, httpx, Streamlit,
Docker) y tus prácticas anteriores. No se permite usar asistentes de IA.

## Contexto

Una red de centros de salud pierde muchas horas de consulta porque hay
pacientes que no se presentan a su cita y no avisan. Quieren saber qué citas
tienen más riesgo, para llamar antes a esos pacientes o reasignar el hueco. El
equipo de datos ha preparado el entrenamiento con datos **sintéticos**, y otro
equipo ha hecho la interfaz en Streamlit. A ti te toca:

- configurar el proyecto;
- escribir los contratos y la función de **preprocesado**;
- cargar el modelo y exponerlo como API protegida con API key;
- conectar la interfaz;
- escribir el `Dockerfile` de la API.

```
Streamlit (HECHO) -> cliente_api.py (C4) -> POST /v1/citas/prediccion -----> FastAPI (C1-C3)
                                            POST /v1/citas/prediccion/lote     |  X-API-Key
                                                                               v
     CitaEntrada / LoteEntrada (B1-B2) -> preprocesar (B3) -> modelo (B4) -> predecir / predecir_lote (B5)
```

El código que recibes **no tiene comentarios `TODO`**. Los ficheros que debes
completar solo traen las firmas (con `raise NotImplementedError`) o clases
vacías. **Todo lo que se pide está en este enunciado.** Puedes añadir los
`import` y las funciones auxiliares que necesites en los ficheros que
completas.

## Arranque

```bash
uv sync
uv run pytest                     # al empezar: casi todo en rojo (o ni arranca: ver A1)
uv run python scripts/nota.py     # nota orientativa por bloques
```

El modelo se entrena con `uv run python -m citas.train` (o con
`uv run entrenar` cuando hayas hecho A1) y se guarda en
`models/modelo_citas.joblib`. El entrenamiento usa tu `preprocesar()` (B3),
así que no podrás entrenar hasta tenerlo hecho.

**Los tests no entrenan el modelo:** usan el fichero que haya en `models/`.

---

## Bloque A - Proyecto y entorno (1,5 puntos)

**A1. `pyproject.toml`.** Arréglalo con comandos de `uv` (`uv.lock` tiene que
quedar actualizado):

- faltan dos dependencias: el servidor ASGI para `uv run uvicorn ...` y la
  librería que usa el proyecto para leer el fichero `.env` (`python-dotenv`);
- `pytest` y `ruff` solo se usan para desarrollar: van en el grupo `dev`;
- no existe el comando `uv run entrenar`, que debe ejecutar `citas.train:main`.

**A2. Qué se versiona y qué no:**

- `.gitignore` debe excluir además `.venv`, `models/` y `.env`, cada uno en su
  propia línea;
- crea `.env.example` con `API_KEY`, `API_URL` y `MODEL_PATH`, con valores de
  ejemplo.

Tests: `tests/test_a_proyecto.py`.

---

## Bloque B - Contratos, preprocesado y modelo (4 puntos)

### B1. `CitaEntrada` (`src/citas/schemas.py`)

| Campo | Tipo | Regla |
|---|---|---|
| `edad` | entero | de 0 a 110 |
| `especialidad` | texto | `general`, `pediatria`, `dermatologia` o `traumatologia`; se aceptan mayúsculas y espacios alrededor (`" GENERAL "` → `"general"`) |
| `dias_antelacion` | entero | de 0 a 180 |
| `distancia_km` | decimal | de 0 a 200 |
| `recordatorio_sms` | booleano | |
| `citas_previas` | entero | de 0 a 200 |
| `faltas_previas` | entero | de 0 a 200 |

- Todos los campos son obligatorios y no se admiten campos que no estén en la
  tabla.
- Cuando un campo no cumple su regla, el error debe señalar **ese campo**.
- **Reglas entre campos**, con estos mensajes exactos:
  1. `faltas_previas` no puede ser mayor que `citas_previas`:
     `Las faltas previas no pueden superar las citas previas`.
  2. En `pediatria`, la edad tiene que ser menor que `EDAD_MAYORIA` (18):
     `Pediatria solo atiende a menores de edad`.

### B2. Resto de contratos (`src/citas/schemas.py`)

**`LoteEntrada`:** un único campo, `citas`, que es una lista de `CitaEntrada`
con entre 1 y `MAX_LOTE` (100) elementos. No admite otros campos.

**`PrediccionSalida`:**

| Campo | Tipo | Regla |
|---|---|---|
| `probabilidad_falta` | decimal | entre 0 y 1 (ambos incluidos) |
| `riesgo` | texto | `bajo`, `medio` o `alto` |
| `version_modelo` | texto | obligatorio |

**`LoteSalida`:**

| Campo | Tipo |
|---|---|
| `resultados` | lista de `PrediccionSalida` |
| `total` | entero |
| `riesgo_alto` | entero |

`LoteSalida` solo describe la respuesta: `total` y `riesgo_alto` se calculan
en la ruta (C3).

### B3. `preprocesar(datos)` (`src/citas/data/features.py`)

Convierte una o varias citas **en bruto** en el `DataFrame` con el que se
entrena y se predice. La usan `train.py` (HECHO) y tu inferencia (B5).

**Entrada.** `datos` puede ser:

1. un `dict` (una cita);
2. un objeto Pydantic (cualquier `BaseModel`, no solo `CitaEntrada`);
3. una `list` de `dict` o `BaseModel`, que pueden venir mezclados;
4. un `pandas.DataFrame` (puede traer columnas de más).

Cada cita trae las variables de `VARIABLES_ENTRADA`.

**Errores:**

- falta alguna variable de `VARIABLES_ENTRADA` → `ValueError` que la nombre;
- lista o `DataFrame` vacíos → `ValueError`;
- cualquier otro tipo (texto, número, `None`, un conjunto, una lista con algo
  que no es `dict` ni `BaseModel`...) → `TypeError`.

**Salida.** Un `DataFrame` con **exactamente las columnas de `VARIABLES`, en
su orden**:

| Variable | Cálculo |
|---|---|
| `edad`, `dias_antelacion`, `distancia_km` | sin cambios |
| `recordatorio_sms` | 1 si es verdadero, 0 si no |
| `tasa_faltas` | `faltas_previas / citas_previas`, redondeado a 2 decimales; **0.0** si `citas_previas` es 0 |
| `paciente_nuevo` | 1 si `citas_previas` es 0, 0 si no |
| `cita_lejana` | 1 si `dias_antelacion > DIAS_CITA_LEJANA` (30), 0 si no |
| `especialidad` | en minúsculas y sin espacios alrededor |

`recordatorio_sms`, `paciente_nuevo` y `cita_lejana` son **enteros**.

Además:

- una fila por cita, en orden, con índice `0, 1, 2...`;
- ningún valor vacío en la salida;
- **no modifica** el objeto que recibe;
- tiene que funcionar con decenas de miles de filas en poco tiempo.

### B4. `cargar_modelo(ruta)` (`src/citas/model/cargador.py`)

`uv run entrenar` guarda el modelo como **un solo fichero `joblib` que
contiene un diccionario**:

```python
{"pipeline": <Pipeline de sklearn>, "columnas": [...], "version": "1.2.0"}
```

- El modelo de una misma ruta se carga **una sola vez** y se reutiliza.
- Si el fichero no existe: `FileNotFoundError` con un mensaje que contenga
  `uv run entrenar`.
- Lanza `ModeloIncompatible` si:
  - el contenido no es un diccionario con **exactamente** las claves de
    `CLAVES_PAYLOAD`;
  - las `columnas` no son exactamente `VARIABLES` (mismas columnas y mismo
    orden);
  - la `version` no es `VERSION_MODELO`.
- Devuelve un `ModeloCargado` (ya definido) con el pipeline y la versión.

### B5. Inferencia (`src/citas/inference.py`)

- `clasificar_riesgo(p)`: `bajo` si p < 0,25; `medio` si p < 0,50; `alto` en
  el resto. Usa las constantes.
- `predecir(entrada, modelo=None)`:
  - si no recibe `modelo`, usa `cargar_modelo()`. (La API le pasará el modelo
    de `obtener_modelo()`, y los tests le pasan modelos falsos);
  - prepara la fila con `preprocesar()`;
  - la probabilidad de falta es la de la clase 1, **redondeada a 3
    decimales**, y el riesgo se calcula con la probabilidad ya redondeada;
  - devuelve un `PrediccionSalida`.
- `predecir_lote(entradas, modelo=None)`: lo mismo para una lista de
  `CitaEntrada`. Devuelve una lista en el mismo orden, llama a
  `predict_proba` **una sola vez** para todo el lote, y con una lista vacía
  devuelve `[]` sin llamar al modelo.

Tests: `tests/test_b_contrato.py`, `tests/test_b_preprocesado.py` y
`tests/test_b_modelo.py`.

---

## Bloque C - API e integración (3,5 puntos)

### C1. `obtener_modelo()` (`app/dependencies.py`)

Devuelve el modelo con `cargar_modelo()`. Si no se puede cargar (no existe o
es incompatible), responde **503** con `{"detail": "Modelo no disponible"}`.
La respuesta no incluye el texto de la excepción.

### C2. `verificar_api_key()` (`app/security.py`)

La cabecera `X-API-Key` debe coincidir con la clave que devuelve
`obtener_api_key()` (ya hecha, lee `API_KEY`).

- Responde **401** con `{"detail": "API key no valida"}` si no hay clave
  configurada en el servidor, si falta la cabecera, si está vacía o si no
  coincide.
- La comparación debe ser resistente a ataques de temporización, y una clave
  con caracteres no ASCII (por ejemplo `ñ`) nunca debe provocar un 500.

### C3. Router (`app/routers/citas.py`)

- Prefijo `/v1/citas`, etiqueta (`tag`) `citas`.
- **Todas** las rutas exigen la API key; `/health` sigue siendo público. Sin
  una clave válida, el modelo **no** debe llegar a cargarse.
- Las dos rutas reciben el modelo con `ModeloDep` y documentan **401** y
  **503** en `responses`.

| Ruta | Cuerpo | Respuesta |
|---|---|---|
| `POST /v1/citas/prediccion` | `CitaEntrada` | `PrediccionSalida` |
| `POST /v1/citas/prediccion/lote` | `LoteEntrada` | `LoteSalida`: los resultados en orden, `total` (cuántas citas hay) y `riesgo_alto` (cuántas tienen riesgo `alto`) |

### C4. `consultar(valores, cliente=None)` (`frontend/cliente_api.py`)

`frontend/app.py` está hecho y **no se toca**: llama a `consultar(valores)`
con un diccionario con los campos de `CitaEntrada`. `crear_cliente()` ya está
hecha.

- Hace `POST /v1/citas/prediccion` con `valores` como JSON.
- Si recibe un `cliente`, lo usa y **no** lo cierra. Si no lo recibe, usa
  `crear_cliente()` y lo cierra al terminar, **pase lo que pase**.
- **Nunca** lanza una excepción.

| Resultado | `Respuesta` |
|---|---|
| `200` con un cuerpo que cumple `PrediccionSalida` | `ok=True`, `prediccion` |
| `422` | `ok=False`, `errores=traducir_errores(detail)` (ya hecha) |
| `401` | `ok=False`, `errores=[MENSAJE_NO_AUTORIZADO]` |
| `503` | `ok=False`, `errores=[MENSAJE_MODELO_NO_DISPONIBLE]` |
| La API no responde (cualquier `httpx.RequestError`) | `ok=False`, `errores=[MENSAJE_API_NO_DISPONIBLE]` |
| Cualquier otra cosa (500, 404, un 200 que no cumple el contrato o no es JSON...) | `ok=False`, `errores=[MENSAJE_ERROR_INESPERADO]` |

Tests: `tests/test_c_api.py` y `tests/test_c_frontend.py`.

---

## Bloque D - Docker (1 punto)

Escribe un `Dockerfile` en la raíz que empaquete la API y un `.dockerignore`.
Sigue la plantilla de clase (imagen de `uv`, usuario sin privilegios y
`uvicorn` desde el entorno virtual), adaptada a este proyecto.

**`Dockerfile`:**

- Imagen base: `ghcr.io/astral-sh/uv:python3.12-bookworm-slim`. Directorio
  de trabajo `/app`.
- Caché de capas: primero copia **solo** `pyproject.toml` y `uv.lock` e
  instala las dependencias; después copia el resto del código.
- Todos los `uv sync` usan el lock sin modificarlo y **sin dependencias de
  desarrollo**.
- El código es un paquete (`src/citas`) que también hay que instalar: después
  de copiar el código, vuelve a sincronizar.
- El modelo se **entrena durante la construcción**, después de copiar el
  código.
- Ningún secreto en la imagen: ni `.env` ni `API_KEY` (se pasa con
  `docker run -e`).
- Añade `/app/.venv/bin` al `PATH` y ejecuta la API con un usuario **sin
  privilegios**, al que se cambia después de entrenar.
- Expone el puerto 8000. `CMD` en **formato exec** que arranque uvicorn con
  `app.main:app` en `0.0.0.0:8000`, sin `--reload`.

**`.dockerignore`:** excluye al menos `.venv`, `.env`, `models`,
`__pycache__` y `.git`.

Los tests (`tests/test_d_docker.py`) solo leen los ficheros. Comprueba
también que la imagen funciona (con Docker Desktop abierto):

```bash
docker build -t citas-api .
docker run --rm -p 8000:8000 -e API_KEY=una-clave citas-api
curl http://localhost:8000/health
```

---

## Comprobación final

```bash
uv run python scripts/nota.py
cp .env.example .env                       # y pon una clave de ejemplo
uv run uvicorn app.main:app --reload       # terminal 1
uv run streamlit run frontend/app.py       # terminal 2
```

Prueba en el navegador:

1. una cita normal;
2. un paciente nuevo (0 citas previas);
3. más faltas que citas previas;
4. pediatría con un adulto;
5. la API apagada.

Comprueba también `/docs`.

## Normas

- No modifiques los tests, `frontend/app.py`, `train.py`, `scripts/nota.py` ni
  los elementos marcados como **HECHO**.
- No cambies los nombres ni las firmas de lo que se te da.
- La nota de `scripts/nota.py` es **orientativa**: también se valorará la
  claridad del código, que la aplicación funcione arrancada y que la imagen
  Docker se construya y arranque.
- Entrega: repositorio con el proyecto, sin `.venv/`, `models/` ni `.env`.

## Reparto orientativo del tiempo

A (10 min) → B1-B2 (25 min) → B3 (25 min) → B4-B5 (25 min) → C1-C3 (30 min)
→ C4 (15 min) → D (10 min) → comprobación final (10 min).
