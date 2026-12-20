"""Historial de análisis. Cada usuario ve los suyos; el administrador, todos."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, defer, joinedload

from app.errores import ErrorAPI
from app.esquemas import AnalisisDetalle, AnalisisResumen, Pagina, Respuesta
from app.modelos import Analisis, Usuario
from app.seguridad import SesionBD, UsuarioActual

ruta = APIRouter(prefix="/analisis", tags=["Historial"])


def _resumen(a: Analisis) -> dict:
    return {"id": a.id, "nombre": a.nombre, "tipo": a.tipo, "parametros": a.parametros,
            "ejecutado_en": a.ejecutado_en, "usuario_id": a.usuario_id, "usuario": a.usuario.usuario}


def _buscar(sesion: Session, analisis_id: int, actual: Usuario) -> Analisis:
    registro = sesion.get(Analisis, analisis_id)
    if not registro:
        raise ErrorAPI(404, "El análisis solicitado no existe")
    if actual.rol != "administrador" and registro.usuario_id != actual.id:
        raise ErrorAPI(403, "No tiene permisos para acceder a este análisis")
    return registro


@ruta.get("", response_model=Respuesta[Pagina[AnalisisResumen]], summary="Listar análisis")
def listar(
    sesion: SesionBD,
    actual: UsuarioActual,
    tipo: Literal["clasificacion", "regresion", "mejor_k"] | None = None,
    usuario_id: Annotated[int | None, Query(description="Solo para el administrador")] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
    desde: Annotated[int, Query(ge=0, description="Cuántos registros omitir")] = 0,
):
    """Del más reciente al más antiguo."""
    if actual.rol != "administrador":
        if usuario_id not in (None, actual.id):
            raise ErrorAPI(403, "No tiene permisos para consultar análisis de otros usuarios")
        usuario_id = actual.id
    filtros = []
    if usuario_id is not None:
        filtros.append(Analisis.usuario_id == usuario_id)
    if tipo:
        filtros.append(Analisis.tipo == tipo)

    total = sesion.scalar(select(func.count(Analisis.id)).where(*filtros))
    registros = sesion.scalars(
        select(Analisis).where(*filtros)
        .options(joinedload(Analisis.usuario), defer(Analisis.datos), defer(Analisis.resultados))
        .order_by(Analisis.id.desc()).limit(limite).offset(desde)
    ).all()
    return {"mensaje": "Análisis obtenidos correctamente",
            "resultados": {"total": total, "elementos": [_resumen(a) for a in registros]}}


@ruta.get("/{analisis_id}", response_model=Respuesta[AnalisisDetalle], summary="Consultar un análisis")
def consultar(analisis_id: int, sesion: SesionBD, actual: UsuarioActual):
    """Incluye los datos, los parámetros y los resultados guardados."""
    a = _buscar(sesion, analisis_id, actual)
    return {"mensaje": "Análisis obtenido correctamente",
            "resultados": {**_resumen(a), "datos": a.datos, "resultados": a.resultados}}


@ruta.delete("/{analisis_id}", response_model=Respuesta[AnalisisResumen], summary="Eliminar un análisis")
def eliminar(analisis_id: int, sesion: SesionBD, actual: UsuarioActual):
    registro = _buscar(sesion, analisis_id, actual)
    salida = _resumen(registro)
    sesion.delete(registro)
    sesion.commit()
    return {"mensaje": "Análisis eliminado correctamente", "resultados": salida}
