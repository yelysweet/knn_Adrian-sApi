"""Inicio de sesión, registro y perfil."""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app import config
from app.esquemas import Credenciales, RegistroUsuario, Respuesta, SesionIniciada, UsuarioSalida
from app.rutas.usuarios import guardar_usuario
from app.seguridad import SesionBD, UsuarioActual, autenticar, crear_token

ruta = APIRouter(tags=["Autenticación"])


@ruta.post("/login", response_model=Respuesta[SesionIniciada], summary="Iniciar sesión")
def login(datos: Credenciales, sesion: SesionBD):
    """Comprueba las credenciales y devuelve un token JWT."""
    cuenta = autenticar(sesion, datos.usuario, datos.contrasena)
    return {"mensaje": "Sesión iniciada correctamente", "resultados": {
        "token_acceso": crear_token(cuenta), "expira_en_segundos": config.MINUTOS_TOKEN * 60,
        "usuario": cuenta}}


@ruta.post("/token", include_in_schema=False)
def token_swagger(formulario: Annotated[OAuth2PasswordRequestForm, Depends()], sesion: SesionBD):
    """Mismo inicio de sesión con el formato OAuth2 que exige el botón Authorize de Swagger."""
    cuenta = autenticar(sesion, formulario.username, formulario.password)
    return {"access_token": crear_token(cuenta), "token_type": "bearer"}


@ruta.post("/registro", response_model=Respuesta[UsuarioSalida], status_code=201,
           summary="Crear una cuenta")
def registrar(datos: RegistroUsuario, sesion: SesionBD):
    """Crea una cuenta con rol de usuario. Solo un administrador puede asignar otro rol."""
    cuenta = guardar_usuario(sesion, datos.usuario, datos.nombre, datos.contrasena, "usuario")
    return {"mensaje": "Cuenta creada correctamente", "resultados": cuenta}


@ruta.get("/perfil", response_model=Respuesta[UsuarioSalida], summary="Ver mi cuenta")
def perfil(actual: UsuarioActual):
    return {"mensaje": "Perfil obtenido correctamente", "resultados": actual}
