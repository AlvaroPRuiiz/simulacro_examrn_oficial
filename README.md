# Simulacro de MLOps resuelto, paso a paso

Solucion completa del simulacro de examen de Operacion de Modelos (citas medicas):
proyecto con uv, contratos Pydantic, preprocesado, carga del modelo, API FastAPI
con API key, cliente para el frontend Streamlit y Dockerfile.
Verificada: bateria oficial de tests 180/180 y nota 10,00/10 con `scripts/nota.py`.
El codigo es deliberadamente sencillo: bucles `for` claros y comentarios breves,
para poder explicar y defender cada linea.

## El mapa del examen

El simulacro te da un proyecto a medias: una red de centros de salud quiere predecir que pacientes faltaran a su cita para llamarles antes. El entrenamiento con datos sinteticos (train.py) y la interfaz de Streamlit (frontend/app.py) ya estan hechos. Tu escribes lo demas: la configuracion del proyecto (A), los contratos y el preprocesado (B), la API con su seguridad (C) y el Dockerfile (D).

Todas las piezas forman una sola cadena. Entenderla es la mitad del examen:

```text
Streamlit (HECHO) -> cliente_api.consultar (C4) -> POST /v1/citas/prediccion -> FastAPI

Dentro de la API:
  verificar_api_key (C2) -> obtener_modelo (C1) -> la ruta (C3)
    -> predecir / predecir_lote (B5)
      -> preprocesar (B3) -> pipeline de sklearn (B4 lo carga del disco)

Los contratos de Pydantic (B1, B2) vigilan la entrada y la salida de todo eso.
```

### En que orden conviene trabajar, y por que

- Primero A: sin uvicorn ni python-dotenv instalados, nada arranca. Son 10 minutos y te dejan el entorno sano.
- Despues B1-B3: los contratos y preprocesar. B3 es la pieza central: train.py la usa para entrenar y B5 la usa para predecir. Hasta que B3 no existe, no puedes entrenar el modelo, y sin modelo en disco muchos tests no pueden correr.
- En cuanto B3 funcione, entrena ya: uv run entrenar. Los tests no entrenan; usan el fichero que haya en models/.
- Luego B4 y B5 (cargar el modelo y predecir), que dependen de todo lo anterior.
- Despues C: la API monta lo de B detrás de rutas HTTP. C4 al final, porque solo conecta lo que ya existe.
- D el ultimo: es texto estatico, no depende de nada y no bloquea nada.

Esta guia esta verificada: he implementado exactamente esta solucion en una copia del repo y la bateria oficial de tests da 180 de 180, nota 10,00 sobre 10 con scripts/nota.py. Lo que lees aqui es lo que hay que escribir, explicado linea a linea.

> **Clave:** No tienes que inventar nada: todo lo que se pide esta en el enunciado. Tu trabajo es traducir cada frase del enunciado a una o dos lineas de codigo.

## Las piezas de Python que usa todo el simulacro

La guia da por sabidas algunas piezas de Python que el profesor tambien dara por sabidas. Aqui van todas, explicadas con ejemplos del propio simulacro. Si entiendes esta seccion, ninguna linea de la solucion te resultara magica.

### self y cls: de quien es el metodo

Dentro de una clase, un metodo normal siempre recibe como primer parametro el objeto concreto, y por costumbre se llama self. Cuando escribes self.especialidad, hablas de la especialidad DE ESA cita en particular. Python lo rellena solo al llamar: cita.descripcion() es en realidad Cita.descripcion(cita).

```python
class Cita:
    def descripcion(self):          # self = una cita concreta
        return f"Cita de {self.especialidad}"

    @classmethod
    def desde_dict(cls, datos):     # cls = la clase Cita (el molde)
        return cls(**datos)         # cls(...) crea una Cita nueva

    @staticmethod
    def es_hora_valida(hora):       # ni self ni cls
        return 0 <= hora < 24
```

- self: el objeto ya creado. El metodo lee o cambia los datos de ESE objeto.
- cls: la clase, el molde. Se usa cuando todavia no hay objeto (por ejemplo, para crearlo) o cuando la operacion habla de la clase en general. cls(**datos) equivale a Cita(**datos), pero sin escribir el nombre a mano: si la clase cambia de nombre, el metodo sigue funcionando.
- staticmethod: una funcion que vive dentro de la clase por organizacion, pero no usa ni el objeto ni la clase. No recibe ni self ni cls.

Por que el field_validator de B1 lleva @classmethod y cls: un validador de campo se ejecuta ANTES de que el objeto exista. Estas comprobando el valor con el que se construira la CitaEntrada, asi que no hay self disponible todavia; Pydantic te pasa la clase (cls) y el valor en bruto. Por eso es def normalizar_especialidad(cls, valor).

En cambio el model_validator(mode="after") si usa self (reglas_entre_campos(self)): se ejecuta con el objeto ya construido y necesita mirar varios campos a la vez (self.edad, self.especialidad, self.faltas_previas). Regla rapida para el examen: si trabajas con el material ANTES de construir el objeto, cls; si compruebas el objeto YA construido, self.

Y funciones como preprocesar, predecir o consultar no tienen ni self ni cls: no son metodos de ninguna clase, son funciones sueltas de un modulo. No todo en Python vive dentro de una clase.

### Los decoradores: el @ de encima de una funcion

Un decorador es una funcion que envuelve a otra para darle un papel. Escribir @algo encima de def f(...) significa: registra o transforma f segun lo que diga algo. No cambia lo que la funcion calcula; cambia quien la llama y cuando. Los que salen en el simulacro:

- @field_validator("especialidad") y @model_validator(mode="after"): registran la funcion como validador en Pydantic. Tu nunca llamas a normalizar_especialidad a mano; Pydantic la llama al construir cada objeto.
- @router.post("/prediccion", ...): registra la funcion como manejadora de esa ruta. Tampoco la llamas tu: la llama FastAPI cuando llega una peticion POST a esa direccion.
- @dataclass: genera por ti el constructor y otras piezas. ModeloCargado solo declara sus dos campos (pipeline y version) y el decorador crea el __init__, por eso funciona ModeloCargado(pipeline=..., version=...) sin escribirlo. frozen=True hace el objeto inmutable: una vez creado no se puede cambiar.
- @pytest.mark.parametrize(...): en los tests, ejecuta el mismo test muchas veces, una por cada valor de la lista. Por eso hay 180 tests con pocos def.

### Las anotaciones de tipos: los dos puntos y la flecha

```python
def predecir(entrada: CitaEntrada, modelo: ModeloCargado | None = None) -> PrediccionSalida:
```

Se lee: entrada es una CitaEntrada; modelo es un ModeloCargado o None, y si no se pasa, vale None; la funcion devuelve una PrediccionSalida. Ojo: Python por si solo NO comprueba estos tipos, son una guia para ti, para el editor y para las herramientas. Quienes si los usan de verdad son Pydantic (para validar y convertir los datos) y FastAPI (para validar peticiones y generar la documentacion). Por eso el contrato de B1 se escribe entero con anotaciones.

- list[CitaEntrada]: una lista en la que cada elemento es una CitaEntrada.
- str | None: un texto o None. La barra | se lee "o".
- dict[Path, ModeloCargado]: un diccionario cuyas claves son rutas y cuyos valores son modelos. Es la cache de B4.
- Annotated[str | None, Header()]: el tipo mas una instruccion extra para FastAPI: este parametro sale de una cabecera HTTP. Annotated[ModeloCargado, Depends(obtener_modelo)] es lo mismo con una dependencia, y se guardo con el nombre ModeloDep para no repetir el chorizo en cada ruta.

### Depends: quien llama a quien

Depends(obtener_modelo) no ejecuta obtener_modelo ahi donde esta escrito. Le dice a FastAPI: cuando entre una peticion, ejecuta obtener_modelo() y entrega el resultado como este parametro. El flujo entero lo maneja FastAPI: resuelve las dependencias (primero la API key del router, luego el modelo), valida el cuerpo con tu contrato y solo entonces ejecuta tu funcion. Por eso las rutas tienen dos lineas: todo lo demas pasa alrededor.

### def normal o async def

Todas las funciones del simulacro son def normales (sincronas). async def solo se necesita cuando dentro de la funcion vas a esperar algo con await, tipicamente una llamada de red con un cliente asincrono. Aqui el cliente es httpx.Client (sincrono) y el modelo predice en local, asi que no hay nada que esperar: def a secas. FastAPI ademas ejecuta las funciones sincronas en hilos aparte para no bloquear el servidor. Poner async def sin ningun await dentro no aporta nada.

### raise, return, except y finally

return devuelve el resultado normal. raise lanza un error que corta la funcion y sube hasta que alguien lo captura con except; si nadie lo captura, el programa se rompe. En el simulacro: un validador hace raise ValueError y Pydantic lo convierte en un 422; obtener_modelo hace raise HTTPException(503) y FastAPI lo convierte en la respuesta 503; consultar captura todo con except para cumplir la regla de no lanzar nunca. Y finally se ejecuta siempre, tanto si hubo return como si hubo error: es el sitio de cerrar el cliente.

### is y == no son lo mismo

== compara valores: dos objetos distintos pueden ser iguales. is compara identidad: pregunta si son el MISMO objeto en memoria. Con None se usa siempre is (if modelo is None) porque None es unico. El test de la cache de B4 usa is a proposito: exige que dos llamadas a cargar_modelo devuelvan exactamente el mismo objeto, no uno con los mismos datos.

### Lo minimo de Docker

Una imagen es la plantilla construida con docker build a partir del Dockerfile; un contenedor es una imagen en marcha (docker run). -p 8000:8000 conecta el puerto 8000 de tu maquina con el 8000 del contenedor. -e API_KEY=una-clave define una variable de entorno solo para esa ejecucion: asi entra el secreto sin quedar guardado en la imagen. Las capas y su cache estan explicadas en el bloque D.

## Proyecto y entorno (1,5 puntos)

Tres arreglos en pyproject.toml, un .gitignore mas completo y un .env.example. Nada de logica aqui; es saber como se configura un proyecto con uv.

### A1. pyproject.toml

El pyproject que recibes tiene tres fallos: faltan dos dependencias (uvicorn, el servidor ASGI que ejecuta la API, y python-dotenv, la libreria que app/config.py usa para leer el fichero .env), pytest y ruff estan como dependencias normales cuando solo se usan para desarrollar, y no existe el comando entrenar. Se arregla con comandos de uv, no editando a mano, porque asi uv.lock queda actualizado solo (y hay un test que abre uv.lock y comprueba que cuadra):

```bash
uv add uvicorn python-dotenv
uv remove pytest ruff
uv add --group dev pytest ruff
```

Despues se anade el script al pyproject y se regenera el lock:

```toml
[project.scripts]
entrenar = "citas.train:main"
```

```bash
uv lock
```

- Por que uvicorn: FastAPI define la aplicacion, pero no la sirve. Uvicorn es el servidor que escucha en un puerto y le pasa las peticiones. Sin el, uv run uvicorn app.main:app no existe.
- Por que python-dotenv: app/config.py llama a load_dotenv() para que API_KEY se pueda poner en un fichero .env en vez de exportarla a mano. Si la libreria falta, la API ni importa.
- Por que pytest y ruff van al grupo dev: la aplicacion no los necesita para funcionar, solo los necesitas tu mientras desarrollas. Moverlos importa de verdad en el bloque D: el uv sync --no-dev de la imagen los salta y la imagen queda mas pequena. En produccion no quieres herramientas de test.
- Que es [project.scripts]: declara un comando. entrenar = "citas.train:main" significa: cuando alguien ejecute uv run entrenar, llama a la funcion main() del modulo citas.train. Por eso el enunciado puede decir uv run entrenar como si fuera un programa instalado.
- Que pasaria si editas pyproject a mano y no haces uv lock: el lock seguiria describiendo el proyecto viejo, uv sync --locked (el del Docker) fallaria o instalaria otra cosa, y el test que lee uv.lock fallaria.

### A2. Que se versiona y que no

Al .gitignore se le anaden tres lineas, cada una en la suya (el test las busca como lineas exactas):

```gitignore
.venv
models/
.env
```

Por que esas tres: .venv es el entorno virtual, se regenera con uv sync y pesa cientos de megas, no pertenece al repo. models/ contiene el modelo entrenado, que se regenera con uv run entrenar (y en el examen la entrega debe ir sin el). .env contiene la API key, un secreto: los secretos nunca se suben a un repositorio.

Y se crea .env.example, la plantilla publica que dice que variables hay que definir, con valores de ejemplo (nunca la clave real):

```text
API_KEY=cambia-esta-clave
API_URL=http://localhost:8000
MODEL_PATH=models/modelo_citas.joblib
```

La idea: quien clone el repo copia .env.example a .env y rellena sus valores. El ejemplo si se versiona, el .env real no. Fijate que las variables son exactamente las que leen app/config.py (API_KEY) y frontend/cliente_api.py (API_URL, API_KEY) y citas/config.py (MODEL_PATH).

## El contrato de una cita: CitaEntrada

Un contrato Pydantic es una clase que dice exactamente que pinta tiene un dato valido. FastAPI la usa sola: si el JSON que llega no la cumple, responde 422 sin que tu codigo se ejecute. Por eso el bloque B empieza aqui: si la entrada esta blindada, todo lo de despues puede confiar en ella. Este es el fichero completo; debajo lo desarmo linea a linea.

```python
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
```

### Linea a linea

```python
model_config = ConfigDict(extra="forbid")
```

Por defecto Pydantic ignora los campos que no conoce: si llega {"edad": 45, "telefono": "600..."}, acepta y tira el telefono a la basura sin avisar. Con extra="forbid" eso es un error de validacion. El enunciado lo exige ("no se admiten campos que no esten en la tabla") y tiene sentido: un campo desconocido suele ser una errata del cliente ("distancia" en vez de "distancia_km") y aceptarlo en silencio esconderia el fallo.

```python
edad: int = Field(ge=0, le=110)
```

Cada campo se declara con su tipo de Python y, si tiene rango, con Field: ge es "greater or equal" (mayor o igual) y le "less or equal". Con eso, edad=-1 o edad=111 producen un ValidationError que senala el campo edad, que es justo lo que piden los tests. Fijate en los tipos elegidos: distancia_km es float porque puede ser 12.5; edad, dias_antelacion, citas_previas y faltas_previas son int; recordatorio_sms es bool. Si pusieras int en distancia, un 12.5 daria error o se truncaria segun la version, y el simulacro manda 12.5 en su caso de prueba.

```python
@field_validator("especialidad")
@classmethod
def normalizar_especialidad(cls, valor: str) -> str:
    limpia = valor.strip().lower()
    if limpia not in ESPECIALIDADES:
        raise ValueError(f"Especialidad desconocida: {valor!r}")
    return limpia
```

Un field_validator es una funcion que se ejecuta sobre UN campo, despues de que Pydantic haya comprobado su tipo. Aqui hace dos cosas en orden, y el orden es la clave:

- Primero normaliza: strip() quita espacios alrededor y lower() pasa a minusculas. Asi " GENERAL ", "General" y "general" acaban siendo lo mismo.
- Despues valida: si lo limpio no esta en la lista de especialidades, lanza ValueError. En Pydantic, un ValueError dentro de un validador se convierte en un error de validacion del campo, no en una excepcion suelta.

Por que en ese orden: si validaras antes de limpiar, " GENERAL " no estaria en la lista y la rechazarias, cuando el enunciado dice que se acepta. Primero se arregla el dato, luego se comprueba. El return devuelve el valor limpio, que es el que se queda guardado en el modelo. Y el @classmethod es obligatorio: Pydantic llama al validador sobre la clase, no sobre un objeto ya creado.

(self, cls, los decoradores y las anotaciones, con ejemplos del simulacro, estan explicados en la seccion Conceptos base.)

Otro detalle fino: si llega None o un numero en especialidad, el validador ni se ejecuta, porque el tipo str ya fallo antes. El error senala igualmente a especialidad, que es lo que pide el test.

```python
@model_validator(mode="after")
def reglas_entre_campos(self):
    if self.faltas_previas > self.citas_previas:
        raise ValueError("Las faltas previas no pueden superar las citas previas")
    if self.especialidad == "pediatria" and self.edad >= EDAD_MAYORIA:
        raise ValueError("Pediatria solo atiende a menores de edad")
    return self
```

Un model_validator ve el objeto entero, asi que sirve para reglas que cruzan campos, algo que un Field de un solo campo no puede expresar. mode="after" significa que se ejecuta cuando TODOS los campos ya estan validados y limpios. Eso es exactamente lo que necesitas, por dos razones:

- self.especialidad ya viene normalizada: puedes comparar con "pediatria" en minusculas aunque el usuario haya escrito " Pediatria ". Con mode="before" recibirias el diccionario en bruto, con espacios y mayusculas, y tendrias que limpiar tu otra vez.
- Si un campo esta mal (edad=-1), la regla entre campos ni se ejecuta: el error que sale es el del campo, que es el que hay que arreglar primero.

Los mensajes tienen que ser exactamente esos (los tests los buscan con match=). Y el return self final es obligatorio: el validador after devuelve el objeto validado; si devuelves None, la instancia se pierde.

### Que pasaria si...

- Si las dos reglas las pusieras en field_validators separados de faltas_previas y edad: no puedes, porque cuando validas un campo aun no tienes garantizado el valor del otro. Las reglas entre campos van siempre en un model_validator.
- Si olvidas extra="forbid": el test que manda "telefono" espera un error y no lo habria; peor aun, en la API real aceptarias JSONs con campos inventados sin enterarte.
- Si el orden de los campos en la clase cambia: no pasa nada, Pydantic valida por nombre, no por posicion.

## Lotes y respuestas

Mismo fichero, tres clases mas cortas.

```python
class LoteEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    citas: list[CitaEntrada] = Field(min_length=1, max_length=MAX_LOTE)
```

list[CitaEntrada] reutiliza el contrato que acabas de hacer: cada elemento de la lista se valida como una CitaEntrada completa, con sus rangos y sus reglas entre campos. Gratis. Y si la segunda cita tiene la edad mal, el error sale con la ruta ("citas", 1, "edad"): que campo, en que posicion de la lista. Eso es lo que comprueba el test y lo que hace que el frontend pueda decirle al usuario que fila esta mal. min_length=1 y max_length=MAX_LOTE (100) cubren "entre 1 y 100 elementos": una lista vacia es un error, igual que una de 101.

```python
class PrediccionSalida(BaseModel):
    probabilidad_falta: float = Field(ge=0, le=1)
    riesgo: Literal["bajo", "medio", "alto"]
    version_modelo: str
```

El contrato de salida: lo que la API promete devolver. probabilidad_falta entre 0 y 1 porque es una probabilidad. Literal["bajo", "medio", "alto"] admite solo esos tres textos; cualquier otro ("critico", por ejemplo) es un error. version_modelo es str obligatorio: si llega None, falla. Por que molestarse en validar la salida: porque en C4 el frontend construye un PrediccionSalida con lo que llega por HTTP, y si la API devolviera algo roto, el error saltaria aqui y no mas tarde en la pantalla.

```python
class LoteSalida(BaseModel):
    resultados: list[PrediccionSalida]
    total: int
    riesgo_alto: int
```

Solo describe la forma de la respuesta del lote. No calcula nada: total y riesgo_alto se rellenan en la ruta (C3). Es un contrato, no logica.

## El preprocesado: la pieza central

preprocesar convierte citas en bruto (tal y como llegan del mundo: un diccionario, un objeto Pydantic, una lista mezclada o un DataFrame) en el DataFrame exacto con el que el modelo se entrena y predice. Es la funcion mas importante del examen: train.py la usa para entrenar y B5 la usa en cada prediccion. Si entrenas con unas columnas y predices con otras, el modelo devuelve basura o explota, asi que esta funcion es la garantia de que ambos lados ven lo mismo.

```python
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
```

### La idea global: primero normalizar, luego calcular una sola vez

La funcion acepta cuatro tipos de entrada distintos. La tentacion es escribir el calculo cuatro veces, una por tipo. La solucion buena es al reves: un primer paso (_a_filas) convierte CUALQUIER entrada a una unica forma comun, una lista de diccionarios, y todo lo demas se escribe una sola vez sobre esa forma. Por eso _a_filas va primero: a partir de ahi, el resto de la funcion ya no necesita saber si le llego una lista o un DataFrame.

### Paso 1: _a_filas, que pasa con cada tipo de entrada

- Un dict (una cita): se envuelve en una lista de un elemento, [dict(datos)]. El dict(datos) es una copia, para no tocar nunca el objeto del que llama.
- Un BaseModel (cualquier modelo Pydantic, no solo CitaEntrada): model_dump() lo convierte a diccionario. Por eso funciona con el modelo Cita de los tests, que tiene los campos en otro orden: model_dump produce pares nombre-valor y el orden deja de importar.
- Una list: se recorre elemento a elemento y cada uno se convierte igual (dict o model_dump). Si algun elemento no es ni dict ni BaseModel (un None, un numero), TypeError. Una lista vacia es ValueError: el tipo esta bien (es una lista) pero el contenido no sirve.
- Un DataFrame: to_dict(orient="records") lo convierte en una lista de diccionarios, uno por fila. Esto, de paso, resuelve dos cosas del enunciado: el indice raro del DataFrame original desaparece (luego se reconstruye 0, 1, 2...) y la funcion no modifica el DataFrame original, porque to_dict crea datos nuevos.
- Cualquier otra cosa (texto, un numero, None, un conjunto): TypeError, porque es un tipo que la funcion no acepta, no un valor malo.

La distincion TypeError / ValueError es un detalle de examen: TypeError cuando el TIPO de lo recibido no esta soportado (un str, un set, una lista con un None dentro); ValueError cuando el tipo es correcto pero el contenido esta mal (lista vacia, falta una variable).

### Paso 2: comprobar que estan todas las variables, antes de calcular nada

```python
faltantes = []
for variable in VARIABLES_ENTRADA:
    if variable not in bruto.columns:
        faltantes.append(variable)
if faltantes:
    raise ValueError(f"Faltan variables de entrada: {', '.join(faltantes)}")
```

Se comprueba la entrada ANTES de tocar nada. Por que aqui y no despues: si faltara citas_previas y calcularas la tasa_faltas primero, pandas daria un KeyError criptico. Comprobando al principio, el error es claro y nombra la variable que falta, que es justo lo que piden los tests (ValueError que la nombre).

### Paso 3: quedarse solo con las columnas de entrada y copiar

```python
df = bruto[VARIABLES_ENTRADA].copy()
```

Dos cosas en una linea. Seleccionar VARIABLES_ENTRADA descarta las columnas de mas (el test manda un DataFrame con una columna id_paciente que no debe llegar al modelo). Y .copy() garantiza que todo lo que modifiquemos despues no toca el DataFrame original de quien llama (hay un test que compara el DataFrame de entrada antes y despues de llamar a preprocesar).

### Paso 4: limpiar lo que viene sucio

```python
df["especialidad"] = df["especialidad"].astype(str).str.strip().str.lower()
df["recordatorio_sms"] = df["recordatorio_sms"].astype(int)
```

Especialidad primero: los datos de entrenamiento traen a proposito valores sucios como " General " y "PEDIATRIA". Si limpiaras solo en la API y no en el preprocesado, el modelo se entrenaria con valores sucios y predecira con valores limpios, y el OneHotEncoder no reconoceria nada. Limpiando dentro de preprocesar, entrenamiento y prediccion limpian igual porque usan la misma funcion. recordatorio_sms pasa de True/False a 1/0: los modelos de sklearn trabajan con numeros, no con booleanos ni textos sueltos.

### Paso 5: calcular las variables nuevas

```python
con_historial = df["citas_previas"] > 0
df["tasa_faltas"] = (df["faltas_previas"] / df["citas_previas"].where(con_historial)).fillna(0.0).round(2)
df["paciente_nuevo"] = (~con_historial).astype(int)
df["cita_lejana"] = (df["dias_antelacion"] > DIAS_CITA_LEJANA).astype(int)
```

tasa_faltas es faltas_previas / citas_previas, pero un paciente sin historial tiene citas_previas = 0 y dividir entre cero da infinito o NaN. El enunciado lo resuelve definiendo tasa 0.0 para ese caso. El truco: .where(con_historial) deja el valor de citas_previas solo donde es mayor que 0 y pone NaN en el resto; la division da NaN en esas filas y fillna(0.0) las convierte en 0.0. El round(2) es la regla del enunciado (2 decimales).

paciente_nuevo se calcula de la misma condicion (citas_previas == 0, el ~ niega con_historial). Fijate por que existen las dos variables: tasa_faltas = 0.0 puede significar "paciente nuevo" o "paciente que nunca ha faltado", y para el modelo son cosas muy distintas. Dandole las dos, el modelo puede distinguirlas. Y cita_lejana usa > estricto sobre 30: con 30 dias NO es lejana, con 31 si. Los bordes exactos son lo que miran los tests (30 da 0, 31 da 1), igual que en clasificar_riesgo.

Todo se hace con operaciones de columna enteras, sin bucles por fila. Por que: el enunciado pide que funcione con decenas de miles de filas en poco tiempo. Una operacion de pandas sobre una columna se ejecuta en codigo C interno; un bucle for por fila en Python es del orden de cien veces mas lento. El test manda 20.000 filas.

### Paso 6: devolver las columnas exactas, en el orden exacto, con indice limpio

```python
return df[VARIABLES].reset_index(drop=True)
```

df[VARIABLES] selecciona y REORDENA: la salida tiene exactamente las 8 columnas que el modelo espera, en el mismo orden con el que se entreno (sklearn guarda feature_names_in_ y se queja si no coinciden). reset_index(drop=True) deja el indice en 0, 1, 2... aunque la entrada trajera otro. Este orden de columnas es la razon de que exista la constante VARIABLES: entrenar y predecir usan la misma lista, asi no pueden desalinearse.

### Que pasaria si la entrada fuera otra cosa (tu pregunta)

- Si fuera una lista en vez de un DataFrame: da igual, _a_filas convierte ambas a lista de diccionarios y el resto es identico. Una lista puede mezclar dicts y objetos Pydantic; un DataFrame no puede traer objetos dentro.
- Si fuera un DataFrame con columnas de mas: se descartan en el paso 3. Si ademas trae indice raro, se pierde en el paso 1 y se reconstruye en el 6.
- Si fuera UN solo objeto Pydantic en vez de una lista: se envuelve en una lista de uno. Por eso predecir (una cita) y predecir_lote (varias) pueden llamar a la misma funcion.
- Si modificaras la entrada en vez de copiarla: en los tests, preprocesar ensuciaria el DataFrame o el diccionario del que llama, y train.py trabajaria sobre datos ya transformados. Por eso cada camino copia (dict(datos), to_dict, .copy()).
- Si calcularas antes de comprobar las variables: un dato incompleto daria un KeyError de pandas en vez de un ValueError claro con el nombre de la variable.

## Cargar el modelo

El entrenamiento guarda UN fichero joblib que contiene un diccionario con tres cosas: el pipeline de sklearn, la lista de columnas con la que se entreno y la version. Guardarlo todo junto hace que el fichero se describa a si mismo: al cargarlo puedes comprobar que el modelo corresponde con el codigo actual antes de usarlo.

```python
"""Carga del modelo (B4)."""
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib

from citas.config import RUTA_MODELO, VERSION_MODELO
from citas.data.features import VARIABLES

CLAVES_PAYLOAD = {"pipeline", "columnas", "version"}


class ModeloIncompatible(ValueError):
    """El fichero existe pero no corresponde con el codigo actual (HECHO)."""


@dataclass(frozen=True)
class ModeloCargado:
    """Modelo listo para predecir (HECHO)."""

    pipeline: Any
    version: str


# Cache sencilla: un diccionario ruta -> modelo ya cargado
_cache: dict[Path, "ModeloCargado"] = {}


def cargar_modelo(ruta: Path = RUTA_MODELO) -> ModeloCargado:
    """Carga el modelo de disco una sola vez por ruta y lo reutiliza."""
    ruta = Path(ruta)
    if ruta in _cache:
        return _cache[ruta]
    if not ruta.exists():
        raise FileNotFoundError(f"No existe {ruta}: entrena primero el modelo con `uv run entrenar`")

    payload = joblib.load(ruta)

    # El fichero tiene que ser un diccionario con exactamente las claves de CLAVES_PAYLOAD
    if not isinstance(payload, dict) or set(payload) != CLAVES_PAYLOAD:
        raise ModeloIncompatible("El fichero no es un payload de modelo valido")
    if list(payload["columnas"]) != list(VARIABLES):
        raise ModeloIncompatible("Las columnas del modelo no coinciden con VARIABLES")
    if payload["version"] != VERSION_MODELO:
        raise ModeloIncompatible(f"Version {payload['version']} distinta de {VERSION_MODELO}")

    modelo = ModeloCargado(pipeline=payload["pipeline"], version=payload["version"])
    _cache[ruta] = modelo
    return modelo
```

El @dataclass(frozen=True) de ModeloCargado te ahorra escribir el constructor a mano y hace el objeto inmutable; esta en Conceptos base.

### Linea a linea

```python
_cache: dict[Path, "ModeloCargado"] = {}
```

Un diccionario a nivel de modulo: sobrevive entre llamadas. Cargar un joblib de disco es lento, y la API va a llamar a cargar_modelo en cada peticion; sin cache leerias el fichero del disco cientos de veces para leer siempre lo mismo. Con la cache, cada ruta se carga una sola vez y se reutiliza. El test lo comprueba con is: dos llamadas deben devolver exactamente el mismo objeto.

```python
if not ruta.exists():
    raise FileNotFoundError(f"No existe {ruta}: entrena primero el modelo con `uv run entrenar`")
```

Si el fichero no existe, el error tiene que decir como arreglarlo: el test exige que el mensaje contenga "uv run entrenar". Es la diferencia entre un error que informa y un error que solo molesta.

```python
if not isinstance(payload, dict) or set(payload) != CLAVES_PAYLOAD:
    raise ModeloIncompatible(...)
if list(payload["columnas"]) != list(VARIABLES):
    raise ModeloIncompatible(...)
if payload["version"] != VERSION_MODELO:
    raise ModeloIncompatible(...)
```

Tres candados, en este orden, y cada uno protege de un desastre distinto:

- Que sea un diccionario con EXACTAMENTE las claves pipeline, columnas y version. set(payload) != CLAVES_PAYLOAD rechaza tanto claves de mas como de menos. Si el fichero fuera otra cosa (un texto, una lista, un dict con otra forma), es que no es un modelo de este proyecto.
- Que las columnas sean exactamente VARIABLES, mismas y en el mismo orden. Un modelo entrenado con otras columnas (o en otro orden) recibiria filas que no entiende: predict_proba fallaria o, peor, daria predicciones sin sentido en silencio.
- Que la version coincida con VERSION_MODELO del codigo. Si maniana cambias el preprocesado y subes VERSION_MODELO, los modelos viejos guardados dejan de cargar en vez de seguir usandose mal. Es la forma de que codigo y modelo avancen juntos.

ModeloIncompatible hereda de ValueError (ya venia dada). Asi, quien capture ValueError la captura tambien, pero la API puede distinguirla de otros errores de valor. Y todo esto ocurre al cargar, no al predecir: mejor fallar rapido y claro en la primera peticion que devolver predicciones malas durante horas.

## La inferencia: predecir

```python
"""Inferencia (B5)."""
from citas.data.features import preprocesar
from citas.model.cargador import ModeloCargado, cargar_modelo
from citas.schemas import CitaEntrada, PrediccionSalida

UMBRAL_MEDIO = 0.25
UMBRAL_ALTO = 0.50


def clasificar_riesgo(probabilidad: float) -> str:
    """Traduce la probabilidad de falta a bajo / medio / alto."""
    if probabilidad < UMBRAL_MEDIO:
        return "bajo"
    if probabilidad < UMBRAL_ALTO:
        return "medio"
    return "alto"


def _probabilidades(filas, modelo: ModeloCargado) -> list[float]:
    """Probabilidad de la clase 1 (falta) de cada fila, redondeada a 3 decimales."""
    probabilidades = []
    # predict_proba devuelve un par [prob_clase_0, prob_clase_1] por fila
    for par in modelo.pipeline.predict_proba(filas):
        probabilidades.append(round(float(par[1]), 3))
    return probabilidades


def _salida(probabilidad: float, modelo: ModeloCargado) -> PrediccionSalida:
    """Monta la respuesta: probabilidad, riesgo (con la prob. ya redondeada) y version."""
    return PrediccionSalida(
        probabilidad_falta=probabilidad,
        riesgo=clasificar_riesgo(probabilidad),
        version_modelo=modelo.version,
    )


def predecir(entrada: CitaEntrada, modelo: ModeloCargado | None = None) -> PrediccionSalida:
    """Predice el riesgo de una cita."""
    if modelo is None:
        modelo = cargar_modelo()
    # Una sola fila: [0] es esa fila y [1] la probabilidad de la clase 1 (falta), como en clase
    probabilidad = round(float(modelo.pipeline.predict_proba(preprocesar(entrada))[0][1]), 3)
    return _salida(probabilidad, modelo)


def predecir_lote(entradas: list[CitaEntrada], modelo: ModeloCargado | None = None) -> list[PrediccionSalida]:
    """Predice varias citas con una sola llamada a predict_proba."""
    if not entradas:
        return []
    if modelo is None:
        modelo = cargar_modelo()
    resultados = []
    for probabilidad in _probabilidades(preprocesar(entradas), modelo):
        resultados.append(_salida(probabilidad, modelo))
    return resultados
```

### clasificar_riesgo

Traduce la probabilidad a una etiqueta con dos umbrales: bajo si p < 0,25, medio si p < 0,50, alto en el resto. Los bordes importan: con p = 0,25 exacto NO es bajo (el < es estricto), es medio; con 0,50 exacto es alto. Y se usan las constantes UMBRAL_MEDIO y UMBRAL_ALTO en vez de escribir 0.25 y 0.50 a mano: si maniana cambian los umbrales, se toca una linea y no se busca por todo el codigo.

### predecir

```python
if modelo is None:
    modelo = cargar_modelo()
```

El parametro modelo es opcional: si no te lo pasan, cargas el real de disco. Esto es inyeccion de dependencias a mano: los tests pasan modelos falsos (uno que devuelve siempre 0,4; otro que devuelve distancia/100) para probar tu codigo sin entrenar nada, y la API pasara el modelo ya cargado de obtener_modelo(). Tu funcion no nota la diferencia: usa modelo.pipeline y modelo.version, que todos tienen.

```python
probabilidades = []
for par in modelo.pipeline.predict_proba(filas):
    probabilidades.append(round(float(par[1]), 3))
return probabilidades
```

predict_proba devuelve, por cada fila, un par [probabilidad de clase 0, probabilidad de clase 1]. La clase 1 es "falta a la cita", asi que te quedas con par[1]. Se redondea a 3 decimales y, ojo al detalle fino: el riesgo se calcula con la probabilidad YA redondeada. El test lo clava: 0,4996 se redondea a 0,5 y el riesgo debe ser alto. Si clasificaras antes de redondear, dirias medio. Por eso _probabilidades redondea primero y _salida clasifica despues.

OJO con [0][1] frente a par[1]: en clase, para UNA sola fila, se escribe predict_proba(fila)[0][1]: el [0] elige la primera (y unica) fila y el [1] la probabilidad de la clase 1. Por eso predecir (una cita) usa [0][1]. Con un lote hay muchas filas y [0][1] solo daria la de la primera, asi que se recorre el resultado y de cada fila (par) se coge par[1]. Es lo mismo: par es una fila, y par[1] es lo que en una sola fila escribirias como [0][1].

Y version_modelo sale de modelo.version, no de una constante: asi un modelo falso de test devuelve su version ("test") y el real devuelve la suya ("1.2.0").

### predecir_lote

- Lista vacia -> devuelve [] sin tocar el modelo. Esta comprobacion va la primera, incluso antes de cargar el modelo: es gratis, y llamar a predict_proba con cero filas puede romper segun el modelo.
- UNA sola llamada a predict_proba para todo el lote. preprocesar ya devuelve un DataFrame con todas las filas y predict_proba las procesa juntas, vectorizado. El test cuenta las llamadas y exige exactamente una. Llamar una vez por cita seria cien veces mas lento con lotes grandes.
- El orden se conserva solo: predict_proba devuelve las probabilidades en el mismo orden de las filas de entrada, asi que el resultado numero 3 corresponde a la cita numero 3.

predecir y predecir_lote comparten casi todo (_probabilidades y _salida): escribir la logica una vez y reutilizarla es lo que garantiza que una cita predicha sola y en lote da exactamente lo mismo (hay un test que lo comprueba con el modelo real).

## El modelo como dependencia y la API key

### C1. obtener_modelo: que es una dependencia de FastAPI

```python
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
```

Una dependencia en FastAPI es una funcion que se ejecuta ANTES de la ruta y cuyo resultado se inyecta como parametro. La linea clave ya venia hecha: ModeloDep = Annotated[ModeloCargado, Depends(obtener_modelo)]. Cuando una ruta declara modelo: ModeloDep, FastAPI llama a obtener_modelo(), y lo que devuelva llega como modelo. Si la dependencia lanza una HTTPException, la ruta ni se ejecuta: FastAPI responde con ese error.

(Annotated, Depends y por que las rutas son def y no async def, en Conceptos base.)

obtener_modelo intenta cargar el modelo y traduce los dos fallos posibles (no existe el fichero, o el fichero no es compatible) a un 503 con el detalle "Modelo no disponible". Por que 503: es el codigo de "servicio no disponible ahora mismo, prueba mas tarde", que describe exactamente la situacion; un 500 diria "error interno" sin mas. Y por que no se incluye el texto de la excepcion: ese texto puede llevar rutas internas del servidor (el test usa /srv/secreto/modelo.joblib a proposito) y las respuestas de error no deben filtrar como esta montado el sistema por dentro.

### C2. verificar_api_key

```python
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
```

```python
def verificar_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
```

FastAPI convierte el parametro x_api_key en la cabecera HTTP X-API-Key (los guiones bajos pasan a guiones). Si la peticion no la trae, vale None. La funcion no devuelve nada cuando todo va bien: su trabajo es lanzar 401 cuando algo va mal.

```python
if not clave or not x_api_key:
    raise HTTPException(status_code=401, detail=MENSAJE_NO_AUTORIZADO)
if not secrets.compare_digest(x_api_key.encode("utf-8"), clave.encode("utf-8")):
    raise HTTPException(status_code=401, detail=MENSAJE_NO_AUTORIZADO)
```

Un solo if con tres motivos de rechazo, en orden de barato a caro:

- not clave: el servidor no tiene API_KEY configurada. Entonces NADIE puede entrar, aunque mande algo. Es la opcion segura: si no hay clave con la que comparar, mejor cerrado que abierto.
- not x_api_key: no hay cabecera o viene vacia. Rechazado sin comparar nada.
- La comparacion: secrets.compare_digest en vez de ==.

Por que compare_digest: la comparacion normal con == va caracter a caracter y se detiene en la primera diferencia. Eso significa que tarda un pelin mas cuantos mas caracteres iniciales sean correctos, y midiendo tiempos de respuesta un atacante podria ir adivinando la clave letra a letra (ataque de temporizacion). compare_digest tarda lo mismo siempre y no filtra esa informacion.

Y por que .encode("utf-8"): compare_digest con str solo acepta caracteres ASCII; si la clave configurada tiene una letra como la ñ, la comparacion lanzaria TypeError y la API responderia 500 (un fallo del servidor) en vez de 401 (no autorizado). Pasando ambas cadenas a bytes UTF-8, cualquier caracter funciona y una clave con ñ simplemente no coincide si no es exacta. Hay un test con API_KEY="año-2026" que exige un 401 limpio.

## Las rutas de la API

```python
"""Rutas /v1/citas/... (C3)."""
from fastapi import APIRouter, Depends

from app.dependencies import MENSAJE_MODELO_NO_DISPONIBLE, ModeloDep
from app.security import MENSAJE_NO_AUTORIZADO, verificar_api_key
from citas.inference import predecir, predecir_lote
from citas.schemas import CitaEntrada, LoteEntrada, LoteSalida, PrediccionSalida

# Documentan 401 y 503 en /docs
RESPUESTAS = {
    401: {"description": MENSAJE_NO_AUTORIZADO},
    503: {"description": MENSAJE_MODELO_NO_DISPONIBLE},
}

router = APIRouter(
    prefix="/v1/citas",
    tags=["citas"],
    # Todas las rutas de este router exigen la API key;
    # al ser una dependencia del router, sin clave valida el modelo ni se carga
    dependencies=[Depends(verificar_api_key)],
)


@router.post("/prediccion", response_model=PrediccionSalida, responses=RESPUESTAS)
def prediccion(cita: CitaEntrada, modelo: ModeloDep) -> PrediccionSalida:
    """Probabilidad de que el paciente falte a una cita."""
    return predecir(cita, modelo)


@router.post("/prediccion/lote", response_model=LoteSalida, responses=RESPUESTAS)
def prediccion_lote(lote: LoteEntrada, modelo: ModeloDep) -> LoteSalida:
    """Prediccion para varias citas, con el resumen del lote."""
    resultados = predecir_lote(lote.citas, modelo)

    # Cuenta cuantas citas salen con riesgo alto
    riesgo_alto = 0
    for resultado in resultados:
        if resultado.riesgo == "alto":
            riesgo_alto += 1

    return LoteSalida(
        resultados=resultados,
        total=len(resultados),
        riesgo_alto=riesgo_alto,
    )
```

### El router: prefijo, etiqueta y el candado comun

```python
router = APIRouter(
    prefix="/v1/citas",
    tags=["citas"],
    dependencies=[Depends(verificar_api_key)],
)
```

Tres decisiones en el constructor. prefix="/v1/citas": todas las rutas del router cuelgan de ahi, asi se escribe una vez. tags=["citas"]: agrupa las rutas en /docs y en el openapi.json (un test lo comprueba). Y lo mas importante, dependencies=[Depends(verificar_api_key)]: una dependencia a nivel de router se ejecuta en TODAS sus rutas.

Por que a nivel de router y no repitiendo Depends en cada ruta: porque no se puede olvidar. Si maniana anades una tercera ruta, queda protegida sola. Y /health sigue siendo publico porque vive en OTRO router (app/routers/health.py), que no tiene esta dependencia.

El orden de ejecucion es otro punto fino: las dependencias del router se resuelven ANTES que los parametros de la ruta. Es decir, primero verificar_api_key y solo si pasa, obtener_modelo. Por eso sin clave valida el modelo no llega ni a cargarse (el test mete un obtener_modelo que falla si se llama, y exige 401). Si lo hicieras al reves, una peticion anonima podria forzar la carga del modelo en disco: trabajo y superficie de ataque regalados.

### Las dos rutas

```python
@router.post("/prediccion", response_model=PrediccionSalida, responses=RESPUESTAS)
def prediccion(cita: CitaEntrada, modelo: ModeloDep) -> PrediccionSalida:
    return predecir(cita, modelo)
```

La ruta en si es una tonteria, y esa es la senal de que la arquitectura esta bien: cita: CitaEntrada hace que FastAPI valide el cuerpo con tu contrato B1 (si no cumple, 422 automatico, antes de ejecutar nada); modelo: ModeloDep inyecta el modelo (o responde 503); y response_model=PrediccionSalida valida y documenta la salida. Toda la logica vive en predecir (B5), la ruta solo conecta.

responses=RESPUESTAS (el diccionario con 401 y 503) NO cambia el comportamiento: es documentacion para el openapi.json y /docs. El test lee openapi.json y exige que ambas rutas declaren esos dos codigos.

```python
resultados = predecir_lote(lote.citas, modelo)
riesgo_alto = 0
for resultado in resultados:
    if resultado.riesgo == "alto":
        riesgo_alto += 1
return LoteSalida(
    resultados=resultados,
    total=len(resultados),
    riesgo_alto=riesgo_alto,
)
```

La ruta del lote recibe un LoteEntrada (B2: ya validado, entre 1 y 100 citas), predice todo de una vez con predecir_lote, y calcula el resumen: total es cuantas citas hay y riesgo_alto cuantas salieron con riesgo "alto". Recuerda: LoteSalida solo describe la respuesta; el calculo se hace aqui, como dice el enunciado.

### Que pasaria si...

- Si pusieras las rutas sin prefijo y escribieras "/v1/citas/prediccion" entero en cada decorador: funciona igual, pero el enunciado pide el prefijo y repetir la base invita a erratas.
- Si olvidaras response_model: la API devolveria lo mismo, pero el openapi no documentaria el esquema de salida y el test de openapi fallaria.
- Si la ruta del lote llamara a predecir en un bucle: daria el mismo resultado, pero con una llamada a predict_proba por cita. El test de B5 cuenta llamadas y exige una sola.

## Conectar el frontend con la API

frontend/app.py ya esta hecho y NO se toca. Llama a consultar(valores) con un diccionario y espera de vuelta un objeto Respuesta con tres campos: ok (booleano), prediccion (un PrediccionSalida si ok) y errores (una lista de frases para el usuario si no ok). La regla de oro del enunciado: consultar NUNCA lanza una excepcion, porque app.py no tiene try/except; cualquier excepcion romperia la pantalla entera en vez de mostrar un mensaje.

```python
def consultar(valores: dict, cliente: httpx.Client | None = None) -> Respuesta:
    """Pide la prediccion a la API y la traduce a una Respuesta. Nunca lanza."""
    propio = cliente is None
    if propio:
        cliente = crear_cliente()
    try:
        respuesta = cliente.post("/v1/citas/prediccion", json=valores)
        if respuesta.status_code == 200:
            try:
                return Respuesta(ok=True, prediccion=PrediccionSalida(**respuesta.json()))
            except ValueError:
                return Respuesta(ok=False, errores=[MENSAJE_ERROR_INESPERADO])
        if respuesta.status_code == 422:
            return Respuesta(ok=False, errores=traducir_errores(respuesta.json()["detail"]))
        if respuesta.status_code == 401:
            return Respuesta(ok=False, errores=[MENSAJE_NO_AUTORIZADO])
        if respuesta.status_code == 503:
            return Respuesta(ok=False, errores=[MENSAJE_MODELO_NO_DISPONIBLE])
        return Respuesta(ok=False, errores=[MENSAJE_ERROR_INESPERADO])
    except httpx.RequestError:
        return Respuesta(ok=False, errores=[MENSAJE_API_NO_DISPONIBLE])
    except Exception:
        return Respuesta(ok=False, errores=[MENSAJE_ERROR_INESPERADO])
    finally:
        if propio:
            cliente.close()
```

### El cliente: propio o prestado

```python
propio = cliente is None
if propio:
    cliente = crear_cliente()
```

Si te pasan un cliente, lo usas (los tests pasan clientes falsos que no salen a la red). Si no, creas uno con crear_cliente(), que ya viene hecha y lleva la URL base y la cabecera X-API-Key. La marca propio recuerda quien es el dueno del cliente, porque eso decide si hay que cerrarlo:

```python
finally:
    if propio:
        cliente.close()
```

El finally se ejecuta SIEMPRE, incluso cuando el try ha hecho return antes. Es exactamente el "lo cierra al terminar, pase lo que pase" del enunciado: si la API responde, si falla la red, si pasa cualquier cosa, el cliente que tu creaste queda cerrado y no quedan conexiones abiertas. Y si el cliente era prestado, no se cierra: su dueno decide cuando cerrarlo (hay un test para cada caso).

### La tabla de respuestas

- 200: se construye PrediccionSalida(**respuesta.json()). Si el cuerpo no es JSON o no cumple el contrato (por ejemplo riesgo: "critico"), salta ValueError dentro del try interno y se devuelve ERROR_INESPERADO. Por que validar: si aceptaras el JSON tal cual, app.py haria COLORES[prediccion.riesgo] mas tarde y explotaria lejos del fallo. Validar en la frontera convierte "la API ha respondido algo raro" en un mensaje limpio.
- 422: la API rechazo los datos con su contrato. El detail trae la lista de errores de Pydantic y traducir_errores (hecha) los convierte a frases con la etiqueta del formulario ("Edad: Input should be..."). Fijate que usa el campo loc de cada error para saber de que campo habla; las reglas entre campos salen como "Cita: Pediatria solo atiende...".
- 401: API key mal -> MENSAJE_NO_AUTORIZADO. 503: modelo no disponible -> su mensaje.
- Cualquier httpx.RequestError (ConnectError, ReadTimeout...): la API no responde, esta caida o no hay red -> MENSAJE_API_NO_DISPONIBLE. RequestError es la clase madre de todos los errores de conexion de httpx, asi que un solo except los cubre todos.
- Cualquier otra cosa (un 500, un 404, un error de programacion inesperado): el except Exception final devuelve MENSAJE_ERROR_INESPERADO. Es el paraguas que cumple "nunca lanza".

El orden de los if importa poco aqui porque los codigos son excluyentes, pero el orden de los except si: primero el especifico (RequestError) y despues el general (Exception), porque Python usa el primero que encaja. Si pusieras Exception primero, una API caida saldria como "error inesperado" en vez de "no se puede conectar".

## El Dockerfile

Este es el Dockerfile que dio el profesor, tal cual. Es el que hay que escribir en el examen.

```dockerfile
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY . /app
RUN uv sync --locked --no-dev
RUN uv run --no-sync entrenar
RUN useradd -m -u 1000 appuser
ENV PATH="/app/.venv/bin:$PATH"
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Linea a linea

```dockerfile
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder
WORKDIR /app
```

La imagen base ya trae Python 3.12 y uv instalados, asi que no hay que instalar ninguno de los dos. slim es la variante pequena de Debian: imagen final mas ligera. AS builder solo le pone nombre a esta etapa; como hay una unica etapa, no cambia nada, pero se deja tal cual. WORKDIR /app hace que todo lo siguiente ocurra dentro de /app.

```dockerfile
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
```

Dos variables de entorno para uv. UV_COMPILE_BYTECODE=1 compila los .py a bytecode al instalar, y asi la API arranca algo mas rapido. UV_LINK_MODE=copy hace que uv copie los ficheros en vez de enlazarlos desde su cache (dentro de Docker la cache esta en otro sistema de ficheros y los enlaces dan avisos).

```dockerfile
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
```

Aqui esta la idea mas importante del Docker de clase: la cache de capas. Docker construye la imagen por capas y, si una capa no ha cambiado, la reutiliza. Las dependencias cambian muy pocas veces y el codigo cambia cada vez. Copiando primero SOLO pyproject.toml y uv.lock e instalando ahi, la capa cara (descargar e instalar todas las librerias) se reutiliza en cada build mientras no toques las dependencias, aunque cambies todo el codigo.

Las tres opciones: --locked exige que uv.lock este al dia con pyproject.toml y lo usa tal cual; si no coinciden, el build falla en vez de actualizar el lock por su cuenta (build reproducible). --no-dev salta el grupo dev (pytest y ruff no van a produccion; por eso importaba moverlos en A1). --no-install-project instala solo las dependencias, no el paquete citas, porque en este punto el codigo aun no esta copiado.

```dockerfile
COPY . /app
RUN uv sync --locked --no-dev
```

Ahora si, todo el codigo (el destino /app es el mismo WORKDIR). Y se repite el uv sync, esta vez sin --no-install-project, para que instale el propio paquete citas (el comando entrenar tambien se crea en este paso). Como las dependencias ya estan en cache, este sync es casi instantaneo.

```dockerfile
RUN uv run --no-sync entrenar
```

El modelo se entrena DURANTE la construccion de la imagen. Es necesario porque .dockerignore excluye models/: el modelo no entra copiandolo, asi que se genera dentro. Al acabar este paso la imagen ya contiene models/modelo_citas.joblib y la API arranca con el modelo listo. --no-sync le dice a uv que no vuelva a sincronizar el entorno (acabamos de hacerlo), solo que ejecute el comando.

```dockerfile
RUN useradd -m -u 1000 appuser
ENV PATH="/app/.venv/bin:$PATH"
USER appuser
```

Por defecto un contenedor corre como root, y root dentro del contenedor es mas privilegio del que una API necesita: si alguien explota un fallo de la aplicacion, mejor que no sea root. Se crea un usuario normal (-m crea su carpeta personal, -u 1000 le da el identificador 1000, el habitual del primer usuario) y se cambia a el con USER. El orden importa y el test lo comprueba: el USER va DESPUES de entrenar, porque entrenar escribe ficheros (el modelo) y eso se hace como root; el usuario nuevo solo necesita leer. El ENV PATH va antes de USER y deja /app/.venv/bin delante del PATH, para poder escribir uvicorn a secas en vez de la ruta completa al entorno virtual.

```dockerfile
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

EXPOSE 8000 documenta el puerto. Y el CMD en formato exec (una lista JSON, no un texto): asi uvicorn es el proceso principal del contenedor (PID 1) y recibe las senales de parada, cosa que no pasa si lo lanzas a traves de una shell. app.main:app porque la aplicacion FastAPI esta en app/main.py y se llama app. --host 0.0.0.0 para que escuche desde fuera del contenedor (con 127.0.0.1 solo seria accesible desde dentro). Y sin --reload: eso es para desarrollar.

### Los secretos no entran en la imagen

Ni ENV ni ARG con la API_KEY, y .dockerignore excluye .env. La clave se pasa al arrancar el contenedor: docker run -e API_KEY=una-clave. Asi la imagen se puede compartir o subir a un registro sin filtrar nada. El .dockerignore del profesor:

```gitignore
.venv
.env
models
__pycache__
**/__pycache__
.git
.pytest_cache
.ruff_cache
```

Excluye el entorno virtual, el .env con secretos, el modelo (se entrena dentro), las carpetas __pycache__ (la forma **/__pycache__ las pilla tambien en subcarpetas), el repositorio git y las caches de pytest y ruff. Tambien acelera el build: el contexto que se manda a Docker no arrastra nada de eso.

Comprobacion manual que pide el enunciado (con Docker Desktop abierto):

```bash
docker build -t citas-api .
docker run --rm -p 8000:8000 -e API_KEY=una-clave citas-api
curl http://localhost:8000/health
```

## Plan del examen y trampas tipicas

### Plan de 2 horas y media

- A (10 min): los tres comandos de uv, el script entrenar, .gitignore y .env.example.
- B1-B2 (25 min): los cuatro contratos. Escribe CitaEntrada con calma: es la base de todo.
- B3 (25 min): _a_filas primero, calculos despues, columnas exactas al final. Entrena en cuanto funcione: uv run entrenar.
- B4-B5 (25 min): cache + tres candados; redondeo antes de clasificar; una sola llamada al lote.
- C1-C3 (30 min): dependencia 503, compare_digest con encode, router con dependencia comun.
- C4 (15 min): propio/prestado, finally, tabla de codigos.
- D (10 min): la plantilla adaptada. Comprobacion final (10 min): scripts/nota.py y las cinco pruebas del navegador.

### Las trampas donde se pierden puntos

- Bordes estrictos: pediatria exige edad MENOR que 18 (18 es adulto). cita_lejana es dias MAYOR que 30 (30 no es lejana). riesgo medio empieza en 0,25 y alto en 0,50, ambos incluidos, porque las comparaciones son < estrictas.
- El riesgo se calcula con la probabilidad YA redondeada a 3 decimales: 0,4996 -> 0,5 -> alto.
- tasa_faltas con citas_previas = 0 es 0.0, no un error ni un NaN.
- faltas_previas puede ser IGUAL a citas_previas (la regla solo rechaza que sea mayor).
- Los mensajes exactos: "Las faltas previas no pueden superar las citas previas", "Pediatria solo atiende a menores de edad", "API key no valida", "Modelo no disponible". Van tal cual, sin tildes donde el enunciado no las pone.
- No modificar lo marcado HECHO ni los tests: si un test falla, el fallo esta en tu codigo, no en el test.
- El orden de las dependencias: la API key se comprueba antes de cargar el modelo. Router con dependencies=[Depends(verificar_api_key)] y lo tienes.
- En Docker: dependencias antes que codigo, entrenar despues de copiar todo, USER despues de entrenar, CMD en formato exec y sin --reload.

### Si te atascas en el examen

- Lee el test correspondiente: los tests son la especificacion exacta, con los casos y los mensajes literales.
- Ejecuta solo ese fichero de tests: uv run pytest tests/test_b_preprocesado.py -x para iterar rapido.
- Y al final, uv run python scripts/nota.py te dice los puntos por bloque para decidir donde invertir el ultimo rato.

Recuerda que puedes consultar la documentacion oficial (uv, Pydantic, pandas, FastAPI, httpx, Streamlit, Docker) y tus practicas. Lo que no se permite son asistentes de IA durante el examen.
