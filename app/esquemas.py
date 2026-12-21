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

def _error(campo: str, detalle: str) -> PydanticCustomError:
    return PydanticCustomError("datos_incoherentes", "{detalle}", {"campo": campo, "detalle": detalle})


class EntradaClasificacion(Entrada):
    nombre: Texto = Field(default="Análisis KNN", description="Nombre para reconocerlo en el historial")
    variables: list[Texto] = Field(min_length=1, max_length=MAX_VARIABLES,
                                   description="Nombre de cada columna de 'datos'")
    datos: Tabla = Field(description="Observaciones conocidas: una fila por observación")
    etiquetas: list[Texto] = Field(description="Clase de cada fila de 'datos'")
    nuevas_observaciones: list[Fila] = Field(min_length=1, max_length=MAX_NUEVAS,
                                             description="Filas que se desea clasificar")
    k: Entero = Field(default=3, ge=1, le=MAX_OBSERVACIONES, description="Cantidad de vecinos")

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "nombre": "Aprobación según estudio y asistencia",
        "variables": ["horas_estudio", "asistencia"],
        "datos": [[2, 55], [3, 60], [4, 58], [3, 70], [8, 90], [9, 85], [7, 95], [10, 92]],
        "etiquetas": ["desaprobado", "desaprobado", "desaprobado", "desaprobado",
                      "aprobado", "aprobado", "aprobado", "aprobado"],
        "nuevas_observaciones": [[8, 88], [3, 62]],
        "k": 3,
    }})

    @model_validator(mode="after")
    def _validar(self):
        if len(set(self.variables)) != len(self.variables):
            raise _error("variables", "Hay nombres de variables repetidos")
        n_variables = len(self.variables)
        for i, fila in enumerate(self.datos, 1):
            if len(fila) != n_variables:
                raise _error(f"datos[{i}]", f"La fila {i} tiene {len(fila)} valores y se esperaban {n_variables}")
        if len(self.etiquetas) != len(self.datos):
            raise _error("etiquetas", f"Hay {len(self.etiquetas)} valores para {len(self.datos)} "
                                      "observaciones; deben ser la misma cantidad")
        if len(set(self.etiquetas)) < 2:
            raise _error("etiquetas", "Se necesitan al menos dos clases distintas")
        if self.k >= len(self.datos):
            raise _error("k", f"k debe ser menor que la cantidad de observaciones ({len(self.datos)})")
        for i, fila in enumerate(self.nuevas_observaciones, 1):
            if len(fila) != n_variables:
                raise _error(f"nuevas_observaciones[{i}]",
                             f"La fila {i} tiene {len(fila)} valores y se esperaban {n_variables}")
        return self


# --- KNN: salida --------------------------------------------------------------

class Vecino(BaseModel):
    observacion: int = Field(description="Número de fila en 'datos', contando desde 1")
    distancia: float
    clase: str


class PrediccionClase(BaseModel):
    observacion: int
    valores: list[float]
    prediccion: str
    votos: dict[str, int] = Field(description="Cantidad de vecinos de cada clase")
    vecinos: list[Vecino]


class ResultadoClasificacion(BaseModel):
    predicciones: list[PrediccionClase]
    exactitud: float = Field(description="Proporción de observaciones conocidas que se clasifican bien")
    conclusion: str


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
    variables: list[str]
    nombre_objetivo: str
    datos: list[list[float]]
    objetivo: list[str]
    nuevas_observaciones: list[list[float]]
