"""Preparación de la base de datos al arrancar."""

import logging
import time

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app import config
from app.basedatos import Base, SesionLocal, motor
from app.modelos import Usuario
from app.seguridad import generar_hash

registro = logging.getLogger("knn")


def _crear_si_falta(sesion: Session, usuario: str, contrasena: str, nombre: str, rol: str) -> None:
    if not usuario or not contrasena:
        return
    usuario = usuario.lower()
    if len(contrasena) < 8 or len(contrasena.encode()) > 72:
        raise RuntimeError(f"La contraseña inicial de '{usuario}' debe tener entre 8 y 72 caracteres.")
    if sesion.scalar(select(Usuario).where(Usuario.usuario == usuario)):
        return
    sesion.add(Usuario(usuario=usuario, nombre=nombre, rol=rol,
                       contrasena_hash=generar_hash(contrasena)))
    try:
        sesion.commit()
    except IntegrityError:      # otro proceso la creó al mismo tiempo
        sesion.rollback()


def preparar_base_datos(intentos: int = 5) -> None:
    """Crea las tablas y las cuentas iniciales; reintenta si la base aún está despertando."""
    for intento in range(1, intentos + 1):
        try:
            Base.metadata.create_all(motor)
            break
        except OperationalError:
            if intento == intentos:
                raise
            registro.warning("Base de datos no disponible (intento %s de %s)", intento, intentos)
            time.sleep(3)
    with SesionLocal() as sesion:
        _crear_si_falta(sesion, config.ADMIN_USUARIO, config.ADMIN_CONTRASENA,
                        config.ADMIN_NOMBRE, "administrador")
        _crear_si_falta(sesion, config.DEMO_USUARIO, config.DEMO_CONTRASENA,
                        config.DEMO_NOMBRE, "usuario")
