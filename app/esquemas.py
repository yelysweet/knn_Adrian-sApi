"""Modelos Pydantic de entrada y salida."""

from datetime import datetime, timezone
from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import (AfterValidator, BaseModel, ConfigDict, Field, StringConstraints,
                      model_validator)
from pydantic_core import PydanticCustomError

MIN_OBSERVACIONES = 5
MAX_OBSERVACIONES = 1000
MAX_VARIABLES = 30
MAX_NUEVAS = 200

T = TypeVar("T")


# --- Respuestas uniformes -------------------------------------------------

class Respuesta(BaseModel, Generic[T]):
    estado: Literal["success"] = "success"
    mensaje: str
    resultados: T


class DetalleError(BaseModel):
    campo: str
    detalle: str


class RespuestaError(BaseModel):
    estado: Literal["error"] = "error"
    mensaje: str
    errores: list[DetalleError] = []


# --- Tipos reutilizables --------------------------------------------------

# strict=True rechaza textos ("5") y booleanos donde se espera un número.
# El límite evita desbordamientos al elevar diferencias a potencias.
Numero = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e9, le=1e9)]
Entero = Annotated[int, Field(strict=True)]
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Fila = Annotated[list[Numero], Field(min_length=1, max_length=MAX_VARIABLES)]
Tabla = Annotated[list[Fila], Field(min_length=MIN_OBSERVACIONES, max_length=MAX_OBSERVACIONES)]


def _limite_bcrypt(valor: str) -> str:
    # bcrypt solo procesa 72 bytes; las tildes y la ñ ocupan más de uno.
    if len(valor.encode()) > 72:
        raise PydanticCustomError("contrasena_larga", "La contraseña es demasiado larga")
    return valor


NombreUsuario = Annotated[str, StringConstraints(
    strip_whitespace=True, to_lower=True, min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")]
Contrasena = Annotated[str, Field(min_length=8, max_length=72), AfterValidator(_limite_bcrypt)]
Rol = Literal["administrador", "usuario"]


def _en_utc(fecha: datetime) -> datetime:
    # SQLite devuelve la fecha sin zona horaria y PostgreSQL con la del servidor.
    return fecha.astimezone(timezone.utc) if fecha.tzinfo else fecha.replace(tzinfo=timezone.utc)


FechaUTC = Annotated[datetime, AfterValidator(_en_utc)]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Autenticación y usuarios ----------------------------------------------

class Credenciales(Entrada):
    usuario: str = Field(min_length=1, max_length=50, examples=["jhair"])
    contrasena: str = Field(min_length=1, max_length=200, examples=["su-contraseña"])


class RegistroUsuario(Entrada):
    usuario: NombreUsuario = Field(description="Letras sin tilde, números, punto, guion o guion bajo",
                                   examples=["adrian.prueba"])
    nombre: Texto = Field(examples=["Adrián (cuenta de prueba)"])
    contrasena: Contrasena = Field(description="Mínimo 8 caracteres", examples=["una-clave-segura"])


class CrearUsuario(RegistroUsuario):
    rol: Rol = "usuario"


class ActualizarUsuario(Entrada):
    nombre: Texto
    rol: Rol
    activo: bool = Field(strict=True)
    contrasena: Contrasena | None = Field(default=None, description="Omitir para no cambiarla")


class UsuarioSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    usuario: str
    nombre: str
    rol: Rol
    activo: bool
    creado_en: FechaUTC


class SesionIniciada(BaseModel):
    token_acceso: str
    tipo_token: Literal["bearer"] = "bearer"
    expira_en_segundos: int
    usuario: UsuarioSalida


# --- KNN: entrada -----------------------------------------------------------

Metrica = Literal["euclidiana", "manhattan", "chebyshev", "minkowski"]
Ponderacion = Literal["uniforme", "distancia"]


def _error(campo: str, detalle: str) -> PydanticCustomError:
    return PydanticCustomError("datos_incoherentes", "{detalle}", {"campo": campo, "detalle": detalle})


class BaseKNN(Entrada):
    """Campos comunes a todos los análisis."""

    nombre: Texto = Field(default="Análisis KNN", description="Nombre para reconocerlo en el historial")
    variables: list[Texto] = Field(min_length=1, max_length=MAX_VARIABLES,
                                   description="Nombre de cada columna de 'datos'")
    datos: Tabla = Field(description="Observaciones conocidas: una fila por observación")
    metrica: Metrica = Field(default="euclidiana", description="Forma de medir la distancia")
    p: float = Field(default=3, ge=1, le=10, allow_inf_nan=False,
                     description="Exponente; solo se usa con la métrica 'minkowski'")
    ponderacion: Ponderacion = Field(
        default="uniforme", description="'distancia' da más peso a los vecinos más próximos")
    estandarizar: bool = Field(default=True, strict=True,
                               description="Lleva cada variable a media 0 y desviación estándar 1")

    @model_validator(mode="after")
    def _validar_tabla(self):
        if len(set(self.variables)) != len(self.variables):
            raise _error("variables", "Hay nombres de variables repetidos")
        esperado = len(self.variables)
        for i, fila in enumerate(self.datos, 1):
            if len(fila) != esperado:
                raise _error(f"datos[{i}]",
                             f"La fila {i} tiene {len(fila)} valores y se esperaban {esperado}")
        return self

    def _validar_objetivo(self, campo: str, valores: list) -> None:
        if len(valores) != len(self.datos):
            raise _error(campo, f"Hay {len(valores)} valores para {len(self.datos)} observaciones; "
                                "deben ser la misma cantidad")


class ConPrediccion(BaseModel):
    k: Entero = Field(default=5, ge=1, le=MAX_OBSERVACIONES, description="Cantidad de vecinos")
    nuevas_observaciones: list[Fila] = Field(min_length=1, max_length=MAX_NUEVAS,
                                             description="Filas que se desea clasificar o predecir")

    def _validar_prediccion(self, n: int, n_variables: int) -> None:
        if self.k >= n:
            raise _error("k", f"k debe ser menor que la cantidad de observaciones ({n})")
        for i, fila in enumerate(self.nuevas_observaciones, 1):
            if len(fila) != n_variables:
                raise _error(f"nuevas_observaciones[{i}]",
                             f"La fila {i} tiene {len(fila)} valores y se esperaban {n_variables}")


def _validar_clases(etiquetas: list[str]) -> None:
    if len(set(etiquetas)) < 2:
        raise _error("etiquetas", "Se necesitan al menos dos clases distintas")


class EntradaClasificacion(BaseKNN, ConPrediccion):
    etiquetas: list[Texto] = Field(description="Clase de cada fila de 'datos'")

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "nombre": "Aprobación según estudio y asistencia",
        "variables": ["horas_estudio", "asistencia"],
        "datos": [[2, 55], [3, 60], [4, 58], [3, 70], [8, 90], [9, 85], [7, 95], [10, 92]],
        "etiquetas": ["desaprobado", "desaprobado", "desaprobado", "desaprobado",
                      "aprobado", "aprobado", "aprobado", "aprobado"],
        "nuevas_observaciones": [[8, 88], [3, 62]],
        "k": 3, "metrica": "euclidiana", "ponderacion": "uniforme", "estandarizar": True,
    }})

    @model_validator(mode="after")
    def _validar(self):
        self._validar_objetivo("etiquetas", self.etiquetas)
        _validar_clases(self.etiquetas)
        self._validar_prediccion(len(self.datos), len(self.variables))
        return self


class EntradaRegresion(BaseKNN, ConPrediccion):
    objetivo: list[Numero] = Field(description="Valor numérico conocido de cada fila de 'datos'")

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "nombre": "Precio según área y antigüedad",
        "variables": ["area_m2", "antiguedad"],
        "datos": [[60, 10], [75, 5], [80, 20], [95, 8], [110, 2], [120, 15], [140, 4], [150, 1]],
        "objetivo": [180, 240, 215, 290, 360, 330, 450, 495],
        "nuevas_observaciones": [[100, 5]],
        "k": 3, "metrica": "euclidiana", "ponderacion": "distancia", "estandarizar": True,
    }})

    @model_validator(mode="after")
    def _validar(self):
        self._validar_objetivo("objetivo", self.objetivo)
        self._validar_prediccion(len(self.datos), len(self.variables))
        return self


class EntradaOptimizacion(BaseKNN):
    tarea: Literal["clasificacion", "regresion"]
    etiquetas: list[Texto] | None = Field(default=None, description="Obligatorio en clasificación")
    objetivo: list[Numero] | None = Field(default=None, description="Obligatorio en regresión")
    k_maximo: Entero = Field(default=15, ge=1, le=50, description="Se prueban los valores de 1 a k_maximo")

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "nombre": "Mejor k para aprobación", "tarea": "clasificacion",
        "variables": ["horas_estudio", "asistencia"],
        "datos": [[2, 55], [3, 60], [4, 58], [3, 70], [8, 90], [9, 85], [7, 95], [10, 92]],
        "etiquetas": ["desaprobado", "desaprobado", "desaprobado", "desaprobado",
                      "aprobado", "aprobado", "aprobado", "aprobado"],
        "k_maximo": 5,
    }})

    @model_validator(mode="after")
    def _validar(self):
        campo, otro = (("etiquetas", "objetivo") if self.tarea == "clasificacion"
                       else ("objetivo", "etiquetas"))
        valores = getattr(self, campo)
        if valores is None:
            raise _error(campo, f"Campo obligatorio cuando la tarea es {self.tarea}")
        if getattr(self, otro) is not None:
            raise _error(otro, f"No corresponde cuando la tarea es {self.tarea}")
        self._validar_objetivo(campo, valores)
        if self.tarea == "clasificacion":
            _validar_clases(valores)
        if self.k_maximo >= len(self.datos):
            raise _error("k_maximo",
                         f"k_maximo debe ser menor que la cantidad de observaciones ({len(self.datos)})")
        return self


# --- KNN: salida --------------------------------------------------------------

class Vecino(BaseModel):
    observacion: int = Field(description="Número de fila en 'datos', contando desde 1")
    distancia: float
    peso: float = Field(description="Proporción del voto o del promedio que aporta")
    valor: str | float = Field(description="Clase o valor conocido del vecino")


class PrediccionClase(BaseModel):
    observacion: int
    valores: list[float]
    prediccion: str
    proporciones: dict[str, float] = Field(description="Proporción del voto recibida por cada clase")
    vecinos: list[Vecino]


class PrediccionValor(BaseModel):
    observacion: int
    valores: list[float]
    prediccion: float
    vecinos: list[Vecino]


class MetricasClase(BaseModel):
    clase: str
    precision: float
    sensibilidad: float
    f1: float
    cantidad: int


class EvaluacionClasificacion(BaseModel):
    metodo: str
    exactitud: float
    exactitud_referencia: float = Field(description="Exactitud de responder siempre la clase más frecuente")
    clases: list[str]
    matriz_confusion: list[list[int]] = Field(description="Filas: clase real. Columnas: clase predicha")
    por_clase: list[MetricasClase]


class EvaluacionRegresion(BaseModel):
    metodo: str
    mae: float
    rmse: float
    r2: float | None


class ResumenModelo(BaseModel):
    observaciones: int
    variables: list[str]
    medias: list[float]
    desviaciones: list[float]


class _ResultadoBase(BaseModel):
    modelo: ResumenModelo
    conclusion: str
    advertencias: list[str]


class ResultadoClasificacion(_ResultadoBase):
    predicciones: list[PrediccionClase]
    evaluacion: EvaluacionClasificacion


class ResultadoRegresion(_ResultadoBase):
    predicciones: list[PrediccionValor]
    evaluacion: EvaluacionRegresion


class PuntajeK(BaseModel):
    k: int
    puntaje: float


class ResultadoOptimizacion(_ResultadoBase):
    tarea: str
    criterio: str
    mejor_k: int
    mejor_puntaje: float
    puntajes: list[PuntajeK]


class AnalisisEjecutado(BaseModel, Generic[T]):
    analisis_id: int
    ejecutado_en: FechaUTC
    resultado: T


# --- Historial ------------------------------------------------------------------

class AnalisisResumen(BaseModel):
    id: int
    nombre: str
    tipo: str
    parametros: dict[str, Any]
    ejecutado_en: FechaUTC
    usuario_id: int
    usuario: str


class AnalisisDetalle(AnalisisResumen):
    datos: dict[str, Any]
    resultados: dict[str, Any]


class Pagina(BaseModel, Generic[T]):
    total: int
    elementos: list[T]


class Ejemplo(BaseModel):
    titulo: str
    descripcion: str
    tarea: Literal["clasificacion", "regresion"]
    variables: list[str]
    nombre_objetivo: str
    datos: list[list[float]]
    objetivo: list[str] | list[float]
    nuevas_observaciones: list[list[float]]
