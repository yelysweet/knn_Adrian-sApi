"""Contraseñas con bcrypt, tokens JWT y control de acceso por rol."""

from datetime import timedelta
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.basedatos import obtener_sesion
from app.errores import ErrorAPI
from app.modelos import Usuario, ahora_utc

SesionBD = Annotated[Session, Depends(obtener_sesion)]

# tokenUrl es la ruta que usa el botón "Authorize" de Swagger.
# auto_error=False permite responder con nuestra estructura de error.
_esquema = OAuth2PasswordBearer(tokenUrl="token", auto_error=False,
                                description="Escriba su usuario y contraseña.")


def generar_hash(contrasena: str) -> str:
    return bcrypt.hashpw(contrasena.encode(), bcrypt.gensalt()).decode()


def verificar_contrasena(contrasena: str, hash_guardado: str) -> bool:
    datos = contrasena.encode()
    return len(datos) <= 72 and bcrypt.checkpw(datos, hash_guardado.encode())


# Se compara contra este hash cuando el usuario no existe, para que el tiempo
# de respuesta no revele qué nombres de usuario están registrados.
_HASH_FICTICIO = generar_hash("usuario-inexistente")


def autenticar(sesion: Session, usuario: str, contrasena: str) -> Usuario:
    cuenta = sesion.scalar(select(Usuario).where(Usuario.usuario == usuario.strip().lower()))
    correcta = verificar_contrasena(contrasena, cuenta.contrasena_hash if cuenta else _HASH_FICTICIO)
    if not cuenta or not correcta:
        raise ErrorAPI(401, "Usuario o contraseña incorrectos")
    if not cuenta.activo:
        raise ErrorAPI(403, "La cuenta está desactivada")
    return cuenta


def crear_token(cuenta: Usuario) -> str:
    ahora = ahora_utc()
    contenido = {
        "sub": str(cuenta.id),
        "rol": cuenta.rol,
        "iat": ahora,
        "exp": ahora + timedelta(minutes=config.MINUTOS_TOKEN),
    }
    return jwt.encode(contenido, config.SECRET_KEY, algorithm=config.ALGORITMO_JWT)


def obtener_usuario_actual(sesion: SesionBD,
                           token: Annotated[str | None, Depends(_esquema)]) -> Usuario:
    if not token:
        raise ErrorAPI(401, "Falta el token de acceso. Inicie sesión")
    try:
        contenido = jwt.decode(token, config.SECRET_KEY, algorithms=[config.ALGORITMO_JWT],
                               options={"require": ["sub", "exp"]})
        usuario_id = int(contenido["sub"])
    except jwt.ExpiredSignatureError:
        raise ErrorAPI(401, "El token de acceso expiró. Inicie sesión nuevamente") from None
    except (jwt.InvalidTokenError, ValueError):
        raise ErrorAPI(401, "El token de acceso no es válido") from None

    # El rol se toma de la base de datos: un cambio de permisos rige de inmediato.
    cuenta = sesion.get(Usuario, usuario_id)
    if not cuenta or not cuenta.activo:
        raise ErrorAPI(401, "La cuenta del token ya no está disponible")
    return cuenta


UsuarioActual = Annotated[Usuario, Depends(obtener_usuario_actual)]


def exigir_administrador(cuenta: UsuarioActual) -> Usuario:
    if cuenta.rol != "administrador":
        raise ErrorAPI(403, "No tiene permisos para realizar esta operación")
    return cuenta


Administrador = Annotated[Usuario, Depends(exigir_administrador)]
