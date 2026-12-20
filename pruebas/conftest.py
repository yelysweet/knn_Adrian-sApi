import os
import secrets
import tempfile

# La configuración se lee al importar la app, así que se define antes.
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["DATABASE_URL"] = os.getenv("PRUEBAS_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/prueba.db"
os.environ["ADMIN_USUARIO"], os.environ["ADMIN_CONTRASENA"] = "adrian", secrets.token_urlsafe(12)
os.environ["DEMO_USUARIO"], os.environ["DEMO_CONTRASENA"] = "jhair", secrets.token_urlsafe(12)

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def cliente():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def _cabecera(cliente, rol):
    r = cliente.post("/login", json={"usuario": os.environ[f"{rol}_USUARIO"],
                                     "contrasena": os.environ[f"{rol}_CONTRASENA"]})
    return {"Authorization": f"Bearer {r.json()['resultados']['token_acceso']}"}


@pytest.fixture(scope="session")
def admin(cliente):
    return _cabecera(cliente, "ADMIN")


@pytest.fixture(scope="session")
def demo(cliente):
    return _cabecera(cliente, "DEMO")


@pytest.fixture
def entrada():
    """Solicitud de clasificación válida."""
    return {
        "nombre": "Prueba", "variables": ["horas", "asistencia"],
        "datos": [[2, 55], [3, 60], [4, 58], [8, 90], [9, 85], [7, 95]],
        "etiquetas": ["no", "no", "no", "si", "si", "si"],
        "nuevas_observaciones": [[8, 88], [3, 57]], "k": 3,
    }
