"""Excepciones propias y conversión de todo error a una estructura JSON uniforme."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

registro = logging.getLogger("knn")


class ErrorAPI(Exception):
    """Error previsto por la aplicación."""

    def __init__(self, codigo: int, mensaje: str, campo: str | None = None,
                 detalle: str | None = None):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.errores = [{"campo": campo, "detalle": detalle or mensaje}] if campo else []


class ErrorProcesamiento(ErrorAPI):
    """El algoritmo no pudo producir un resultado válido con esos datos."""

    def __init__(self, detalle: str):
        super().__init__(422, "No se pudo completar el procesamiento estadístico", "datos", detalle)


def respuesta_error(codigo: int, mensaje: str, errores: list[dict] | None = None) -> JSONResponse:
    cabeceras = {"WWW-Authenticate": "Bearer"} if codigo == 401 else None
    return JSONResponse(
        {"estado": "error", "mensaje": mensaje, "errores": errores or []},
        status_code=codigo, headers=cabeceras,
    )


_MENSAJES_HTTP = {
    404: "La ruta solicitada no existe",
    405: "Método HTTP no permitido para esta ruta",
}


def _traducir(error: dict) -> str:
    """Traduce los mensajes de Pydantic más frecuentes."""
    tipo, ctx = error["type"], error.get("ctx", {})
    traducciones = {
        "missing": "Campo obligatorio",
        "extra_forbidden": "Campo no permitido",
        "json_invalid": "El cuerpo de la solicitud no es un JSON válido",
        "float_type": "Debe ser un número",
        "float_parsing": "Debe ser un número",
        "finite_number": "Debe ser un número finito (no se admite NaN ni infinito)",
        "int_type": "Debe ser un número entero",
        "int_parsing": "Debe ser un número entero",
        "int_from_float": "Debe ser un número entero",
        "bool_type": "Debe ser verdadero o falso (true o false)",
        "string_type": "Debe ser un texto",
        "list_type": "Debe ser una lista",
        "model_attributes_type": "Debe ser un objeto JSON",
        "string_pattern_mismatch": "Tiene caracteres no permitidos",
    }
    if tipo in traducciones:
        return traducciones[tipo]
    if tipo == "greater_than_equal":
        return f"Debe ser mayor o igual que {ctx['ge']}"
    if tipo == "less_than_equal":
        return f"Debe ser menor o igual que {ctx['le']}"
    if tipo == "literal_error":
        return f"Valor no permitido. Opciones: {ctx['expected'].replace(' or ', ' o ')}"
    if tipo == "string_too_short":
        return f"Debe tener al menos {ctx['min_length']} caracteres"
    if tipo == "string_too_long":
        return f"Debe tener como máximo {ctx['max_length']} caracteres"
    if tipo == "too_short":
        return f"Debe tener al menos {ctx['min_length']} elementos (se recibieron {ctx['actual_length']})"
    if tipo == "too_long":
        return f"Debe tener como máximo {ctx['max_length']} elementos"
    return error["msg"]


def _campo(error: dict) -> str:
    """('body', 'datos', 2, 0) se convierte en 'datos[3][1]', contando desde 1."""
    if error.get("ctx", {}).get("campo"):
        return error["ctx"]["campo"]
    if error["type"] == "json_invalid":
        return "cuerpo"
    texto = ""
    for parte in error["loc"][1:]:
        texto += f"[{parte + 1}]" if isinstance(parte, int) else (f".{parte}" if texto else parte)
    return texto or "cuerpo"


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorAPI)
    async def _(_: Request, exc: ErrorAPI):
        return respuesta_error(exc.codigo, exc.mensaje, exc.errores)

    @app.exception_handler(RequestValidationError)
    async def _(_: Request, exc: RequestValidationError):
        # Se limita a 20 para no devolver miles de errores si toda la tabla está mal.
        errores = [{"campo": _campo(e), "detalle": _traducir(e)} for e in exc.errors()[:20]]
        return respuesta_error(422, "Los datos enviados son incorrectos", errores)

    @app.exception_handler(StarletteHTTPException)
    async def _(_: Request, exc: StarletteHTTPException):
        return respuesta_error(exc.status_code, _MENSAJES_HTTP.get(exc.status_code, str(exc.detail)))

    @app.exception_handler(SQLAlchemyError)
    async def _(_: Request, exc: SQLAlchemyError):
        registro.error("Error de base de datos: %s", type(exc).__name__, exc_info=exc)
        if isinstance(exc, (OperationalError, InterfaceError)):
            return respuesta_error(503, "No hay conexión con la base de datos. Intente más tarde")
        return respuesta_error(500, "Error al acceder a la base de datos")

    @app.exception_handler(Exception)
    async def _(_: Request, exc: Exception):
        # El detalle queda en el log del servidor; al cliente no se le expone.
        registro.error("Error no controlado", exc_info=exc)
        return respuesta_error(500, "Error interno del servidor")
