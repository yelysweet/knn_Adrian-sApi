import json
import os
from datetime import timedelta

import jwt
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app import config
from app.basedatos import SesionLocal, obtener_sesion
from app.main import app
from app.modelos import Usuario, ahora_utc


def _es_error(r, codigo, campo=None):
    cuerpo = r.json()
    assert r.status_code == codigo, cuerpo
    assert set(cuerpo) == {"estado", "mensaje", "errores"} and cuerpo["estado"] == "error"
    if campo:
        assert campo in [e["campo"] for e in cuerpo["errores"]], cuerpo


# --- Autenticación ---

def test_login_incorrecto(cliente):
    _es_error(cliente.post("/login", json={"usuario": "adrian", "contrasena": "incorrecta"}), 401)
    _es_error(cliente.post("/login", json={"usuario": "nadie", "contrasena": "x" * 100}), 401)


def test_contrasena_guardada_con_hash(cliente):
    with SesionLocal() as s:
        guardado = s.scalar(select(Usuario).where(Usuario.usuario == "jhair")).contrasena_hash
    assert guardado.startswith("$2") and os.environ["DEMO_CONTRASENA"] not in guardado


def test_token_ausente_invalido_y_vencido(cliente):
    _es_error(cliente.get("/perfil"), 401)
    _es_error(cliente.get("/perfil", headers={"Authorization": "Bearer abc"}), 401)
    ajeno = jwt.encode({"sub": "1", "exp": ahora_utc() + timedelta(hours=1)}, "x" * 40, "HS256")
    _es_error(cliente.get("/perfil", headers={"Authorization": f"Bearer {ajeno}"}), 401)
    vencido = jwt.encode({"sub": "1", "exp": ahora_utc() - timedelta(hours=1)}, config.SECRET_KEY, "HS256")
    r = cliente.get("/perfil", headers={"Authorization": f"Bearer {vencido}"})
    _es_error(r, 401)
    assert "expiró" in r.json()["mensaje"]


def test_authorize_de_swagger(cliente):
    r = cliente.post("/token", data={"username": "jhair", "password": os.environ["DEMO_CONTRASENA"]})
    cab = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert cliente.get("/perfil", headers=cab).json()["resultados"]["usuario"] == "jhair"


# --- Roles y usuarios ---

def test_usuario_no_administra(cliente, demo):
    _es_error(cliente.get("/usuarios", headers=demo), 403)
    _es_error(cliente.delete("/usuarios/1", headers=demo), 403)


def test_registro_no_permite_elegir_rol(cliente):
    datos = {"usuario": "intruso", "nombre": "X", "contrasena": "12345678", "rol": "administrador"}
    _es_error(cliente.post("/registro", json=datos), 422, "rol")


def test_ciclo_de_vida_de_un_usuario(cliente, admin, entrada):
    datos = {"usuario": "Ana.R", "nombre": "Ana", "contrasena": "clave-de-ana"}
    r = cliente.post("/registro", json=datos)
    assert r.status_code == 201 and "contrasena" not in r.text
    uid = r.json()["resultados"]["id"]
    assert r.json()["resultados"]["rol"] == "usuario"
    _es_error(cliente.post("/registro", json=datos), 409, "usuario")

    token = cliente.post("/login", json={"usuario": "ana.r", "contrasena": "clave-de-ana"})
    ana = {"Authorization": f"Bearer {token.json()['resultados']['token_acceso']}"}
    analisis = cliente.post("/knn/clasificacion", json=entrada, headers=ana).json()["resultados"]["analisis_id"]

    cambio = {"nombre": "Ana R", "rol": "usuario", "activo": False}
    assert cliente.put(f"/usuarios/{uid}", json=cambio, headers=admin).status_code == 200
    _es_error(cliente.get("/perfil", headers=ana), 401)
    _es_error(cliente.post("/login", json={"usuario": "ana.r", "contrasena": "clave-de-ana"}), 403)

    assert cliente.delete(f"/usuarios/{uid}", headers=admin).status_code == 200
    _es_error(cliente.get(f"/usuarios/{uid}", headers=admin), 404)
    _es_error(cliente.get(f"/analisis/{analisis}", headers=admin), 404)


def test_administrador_no_se_elimina_a_si_mismo(cliente, admin):
    yo = cliente.get("/perfil", headers=admin).json()["resultados"]["id"]
    _es_error(cliente.delete(f"/usuarios/{yo}", headers=admin), 409)
    _es_error(cliente.put(f"/usuarios/{yo}", headers=admin,
                          json={"nombre": "A", "rol": "usuario", "activo": True}), 409)


# --- Análisis e historial ---

def test_clasificacion_se_guarda_y_respeta_permisos(cliente, admin, demo, entrada):
    r = cliente.post("/knn/clasificacion", json=entrada, headers=demo)
    assert r.status_code == 201
    res = r.json()["resultados"]
    assert [p["prediccion"] for p in res["resultado"]["predicciones"]] == ["si", "no"]

    guardado = cliente.get(f"/analisis/{res['analisis_id']}", headers=demo).json()["resultados"]
    assert guardado["datos"]["datos"] == entrada["datos"] and guardado["parametros"]["k"] == 3
    assert guardado["resultados"] == res["resultado"]
    assert guardado["ejecutado_en"].endswith(("Z", "+00:00"))

    ajeno = cliente.post("/knn/clasificacion", json=entrada, headers=admin).json()["resultados"]["analisis_id"]
    _es_error(cliente.get(f"/analisis/{ajeno}", headers=demo), 403)
    _es_error(cliente.delete(f"/analisis/{ajeno}", headers=demo), 403)
    ids = [a["id"] for a in cliente.get("/analisis", headers=demo).json()["resultados"]["elementos"]]
    assert res["analisis_id"] in ids and ajeno not in ids
    assert cliente.get(f"/analisis/{res['analisis_id']}", headers=admin).status_code == 200
    assert cliente.delete(f"/analisis/{res['analisis_id']}", headers=demo).status_code == 200
    _es_error(cliente.get(f"/analisis/{res['analisis_id']}", headers=demo), 404)


@pytest.mark.parametrize("nombre,ruta,campo", [("iris", "clasificacion", "etiquetas"),
                                               ("viviendas", "regresion", "objetivo")])
def test_ejemplos_completos(cliente, demo, nombre, ruta, campo):
    e = cliente.get(f"/knn/ejemplos/{nombre}", headers=demo).json()["resultados"]
    cuerpo = {"variables": e["variables"], "datos": e["datos"], campo: e["objetivo"]}
    r = cliente.post(f"/knn/{ruta}", headers=demo,
                     json=cuerpo | {"nuevas_observaciones": e["nuevas_observaciones"]})
    assert r.status_code == 201
    r = cliente.post("/knn/mejor-k", json=cuerpo | {"tarea": e["tarea"]}, headers=demo)
    assert r.status_code == 201 and len(r.json()["resultados"]["resultado"]["puntajes"]) == 15


def test_ejemplos_de_swagger_son_validos(cliente, demo):
    esquemas = cliente.get("/openapi.json").json()["components"]["schemas"]
    for ruta, modelo in [("clasificacion", "EntradaClasificacion"), ("regresion", "EntradaRegresion"),
                         ("mejor-k", "EntradaOptimizacion")]:
        assert cliente.post(f"/knn/{ruta}", json=esquemas[modelo]["example"], headers=demo).status_code == 201


# --- Validaciones ---

@pytest.mark.parametrize("cambio,campo", [
    ({"datos": [[1, 2]] * 4, "etiquetas": ["a", "b", "a", "b"]}, "datos"),
    ({"k": 6}, "k"), ({"k": 0}, "k"), ({"k": 2.5}, "k"), ({"k": "3"}, "k"),
    ({"etiquetas": ["no", "si"]}, "etiquetas"), ({"etiquetas": ["no"] * 6}, "etiquetas"),
    ({"datos": [[1, 2], [1], [1, 2], [1, 2], [1, 2], [1, 2]]}, "datos[2]"),
    ({"datos": [[1, 2], [1, "x"], [1, 2], [1, 2], [1, 2], [1, 2]]}, "datos[2][2]"),
    ({"datos": [[1, None], [1, 2], [1, 2], [1, 2], [1, 2], [1, 2]]}, "datos[1][2]"),
    ({"nuevas_observaciones": [[1, 2, 3]]}, "nuevas_observaciones[1]"),
    ({"nuevas_observaciones": []}, "nuevas_observaciones"),
    ({"metrica": "coseno"}, "metrica"), ({"variables": ["a", "a"]}, "variables"), ({"otro": 1}, "otro"),
])
def test_datos_incorrectos(cliente, demo, entrada, cambio, campo):
    _es_error(cliente.post("/knn/clasificacion", json=entrada | cambio, headers=demo), 422, campo)


def test_nan_json_invalido_y_tamano(cliente, demo, entrada):
    cab = demo | {"Content-Type": "application/json"}
    entrada["datos"][0][0] = float("nan")
    _es_error(cliente.post("/knn/clasificacion", content=json.dumps(entrada), headers=cab), 422, "datos[1][1]")
    _es_error(cliente.post("/knn/clasificacion", content="{mal", headers=cab), 422, "cuerpo")
    _es_error(cliente.post("/knn/clasificacion", content=" " * 2_100_000, headers=cab), 413)


def test_valores_extremos(cliente, demo, entrada):
    entrada |= {"metrica": "minkowski", "p": 10, "estandarizar": False}
    entrada["datos"][0] = [1e9, -1e9]
    assert cliente.post("/knn/clasificacion", json=entrada, headers=demo).status_code == 201


def test_mejor_k_exige_el_objetivo_de_la_tarea(cliente, demo, entrada):
    cuerpo = {c: entrada[c] for c in ("variables", "datos")}
    _es_error(cliente.post("/knn/mejor-k", json=cuerpo | {"tarea": "regresion", "k_maximo": 3}, headers=demo),
              422, "objetivo")


# --- Errores generales ---

def test_rutas_y_registros_inexistentes(cliente, demo):
    _es_error(cliente.get("/no-existe"), 404)
    _es_error(cliente.get("/analisis/999999", headers=demo), 404)
    _es_error(cliente.patch("/login"), 405)


def test_base_de_datos_desconectada(cliente):
    caido = create_engine("postgresql+psycopg://u:c@127.0.0.1:1/x")

    def sin_conexion():
        with Session(caido) as s:
            yield s

    app.dependency_overrides[obtener_sesion] = sin_conexion
    try:
        r = cliente.post("/login", json={"usuario": "adrian", "contrasena": "x"})
    finally:
        app.dependency_overrides.clear()
    _es_error(r, 503)
    assert "127.0.0.1" not in r.text


def test_interfaz_y_documentacion(cliente):
    assert cliente.get("/docs").status_code == 200
    assert cliente.get("/salud").json()["estado"] == "success"
