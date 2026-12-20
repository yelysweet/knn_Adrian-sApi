"""Punto de entrada: arma la aplicación FastAPI."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app import config
from app.errores import registrar_manejadores, respuesta_error
from app.esquemas import Respuesta, RespuestaError
from app.inicio import preparar_base_datos
from app.rutas import analisis, autenticacion, knn, usuarios
from app.seguridad import SesionBD

DESCRIPCION = """
Clasifica o predice observaciones según sus **K vecinos más cercanos**.

**Para probarla:** pulse *Authorize*, escriba su usuario y contraseña, abra
`POST /knn/clasificacion` y pulse *Try it out*: el ejemplo ya viene completo.

Toda respuesta tiene la misma forma: `estado`, `mensaje` y `resultados`
(o `errores`, si algo falló).
"""


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    preparar_base_datos()
    yield


app = FastAPI(
    title="API KNN - Adrián", version="1.0.0", description=DESCRIPCION, lifespan=ciclo_de_vida,
    responses={codigo: {"model": RespuestaError, "description": texto} for codigo, texto in {
        401: "Credenciales incorrectas, o token ausente o inválido",
        403: "Sin permisos",
        422: "Datos de entrada incorrectos",
        503: "Sin conexión con la base de datos",
    }.items()},
)

registrar_manejadores(app)


@app.middleware("http")
async def limitar_tamano(solicitud: Request, continuar):
    largo = solicitud.headers.get("content-length", "0")
    if largo.isdigit() and int(largo) > config.TAMANO_MAXIMO_BYTES:
        return respuesta_error(413, "La solicitud supera el tamaño máximo de 2 MB")
    return await continuar(solicitud)


# La autenticación viaja en la cabecera Authorization, no en cookies.
app.add_middleware(CORSMiddleware, allow_origins=config.ORIGENES_CORS, allow_credentials=False,
                   allow_methods=["GET", "POST", "PUT", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"])

app.include_router(autenticacion.ruta)
app.include_router(knn.ruta)
app.include_router(analisis.ruta)
app.include_router(usuarios.ruta)


@app.get("/salud", tags=["Sistema"], response_model=Respuesta[dict[str, str]],
         summary="Comprobar el servicio")
def salud(sesion: SesionBD):
    """Comprueba que la API responde y que la base de datos está conectada."""
    sesion.execute(text("SELECT 1"))
    return {"mensaje": "Servicio operativo", "resultados": {"base_datos": "conectada"}}


# La interfaz se monta al final para que no tape los endpoints.
app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "web", html=True),
          name="interfaz")
