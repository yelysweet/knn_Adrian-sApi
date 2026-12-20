"""Configuración leída de variables de entorno (o de un archivo .env local)."""

import os

from dotenv import load_dotenv

load_dotenv()


def _obligatoria(nombre: str) -> str:
    valor = os.getenv(nombre, "").strip()
    if not valor:
        raise RuntimeError(
            f"Falta la variable de entorno {nombre}. Copie .env.example como .env y complétela."
        )
    return valor


def _normalizar_url_bd(url: str) -> str:
    """Agrega el driver que SQLAlchemy necesita según el motor de base de datos."""
    for prefijo, con_driver in (("mysql://", "mysql+pymysql://"),
                                ("postgres://", "postgresql+psycopg://"),
                                ("postgresql://", "postgresql+psycopg://")):
        if url.startswith(prefijo):
            return con_driver + url[len(prefijo):]
    return url


SECRET_KEY = _obligatoria("SECRET_KEY")
if len(SECRET_KEY) < 32:
    raise RuntimeError("SECRET_KEY debe tener al menos 32 caracteres.")

ALGORITMO_JWT = "HS256"
MINUTOS_TOKEN = int(os.getenv("MINUTOS_TOKEN", "60"))

DATABASE_URL = _normalizar_url_bd(_obligatoria("DATABASE_URL"))

# Cuentas que se crean al arrancar si todavía no existen.
ADMIN_USUARIO = os.getenv("ADMIN_USUARIO", "").strip()
ADMIN_CONTRASENA = os.getenv("ADMIN_CONTRASENA", "")
ADMIN_NOMBRE = os.getenv("ADMIN_NOMBRE", "").strip() or "Administrador"
DEMO_USUARIO = os.getenv("DEMO_USUARIO", "").strip()
DEMO_CONTRASENA = os.getenv("DEMO_CONTRASENA", "")
DEMO_NOMBRE = os.getenv("DEMO_NOMBRE", "").strip() or "Usuario de prueba"

# Orígenes que pueden consumir la API desde un navegador, separados por comas.
ORIGENES_CORS = [o.strip() for o in os.getenv("ORIGENES_CORS", "*").split(",") if o.strip()]

TAMANO_MAXIMO_BYTES = 2 * 1024 * 1024
