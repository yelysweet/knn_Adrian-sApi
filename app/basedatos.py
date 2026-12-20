"""Conexión a la base de datos y sesión por solicitud."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_URL

_argumentos = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

# pool_pre_ping descarta conexiones que el servidor cerró mientras la app estaba inactiva.
motor = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=_argumentos)
SesionLocal = sessionmaker(bind=motor, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def obtener_sesion() -> Iterator[Session]:
    with SesionLocal() as sesion:
        yield sesion
