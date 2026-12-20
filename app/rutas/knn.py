"""Ejecución de los análisis KNN."""

from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.errores import ErrorAPI
from app.esquemas import (AnalisisEjecutado, BaseKNN, Ejemplo, EntradaClasificacion,
                          EntradaOptimizacion, EntradaRegresion, Respuesta, ResultadoClasificacion,
                          ResultadoOptimizacion, ResultadoRegresion)
from app.modelos import Analisis, Usuario
from app.seguridad import SesionBD, UsuarioActual
from app.servicios import knn
from app.servicios.ejemplos import obtener_ejemplo

ruta = APIRouter(prefix="/knn", tags=["Análisis KNN"])

_CAMPOS_DATOS = {"variables", "datos", "etiquetas", "objetivo", "nuevas_observaciones"}


def _parametros(e: BaseKNN) -> knn.Parametros:
    return knn.Parametros(metrica=e.metrica, p=e.p, ponderacion=e.ponderacion,
                          estandarizar=e.estandarizar)


def _guardar(sesion: Session, actual: Usuario, tipo: str, entrada: BaseKNN, resultado: dict) -> dict:
    """Registra el análisis y arma la respuesta."""
    parametros = entrada.model_dump(exclude=_CAMPOS_DATOS | {"nombre"})
    if entrada.metrica != "minkowski":
        parametros.pop("p")
    registro = Analisis(
        usuario_id=actual.id, nombre=entrada.nombre, tipo=tipo, parametros=parametros,
        datos=entrada.model_dump(include=_CAMPOS_DATOS, exclude_none=True), resultados=resultado,
    )
    sesion.add(registro)
    sesion.commit()
    return {"mensaje": "Análisis realizado correctamente", "resultados": {
        "analisis_id": registro.id, "ejecutado_en": registro.ejecutado_en, "resultado": resultado}}


@ruta.post("/clasificacion", status_code=201, summary="Clasificar observaciones",
           response_model=Respuesta[AnalisisEjecutado[ResultadoClasificacion]])
def clasificacion(entrada: EntradaClasificacion, sesion: SesionBD, actual: UsuarioActual):
    """Asigna una clase a cada observación nueva por votación de sus k vecinos más cercanos."""
    resultado = knn.clasificar(entrada.variables, entrada.datos, entrada.etiquetas,
                               entrada.nuevas_observaciones, entrada.k, _parametros(entrada))
    return _guardar(sesion, actual, "clasificacion", entrada, resultado)


@ruta.post("/regresion", status_code=201, summary="Predecir valores numéricos",
           response_model=Respuesta[AnalisisEjecutado[ResultadoRegresion]])
def regresion(entrada: EntradaRegresion, sesion: SesionBD, actual: UsuarioActual):
    """Predice un número para cada observación nueva promediando sus k vecinos más cercanos."""
    resultado = knn.predecir_valor(entrada.variables, entrada.datos, entrada.objetivo,
                                   entrada.nuevas_observaciones, entrada.k, _parametros(entrada))
    return _guardar(sesion, actual, "regresion", entrada, resultado)


@ruta.post("/mejor-k", status_code=201, summary="Buscar el mejor valor de k",
           response_model=Respuesta[AnalisisEjecutado[ResultadoOptimizacion]])
def mejor_k(entrada: EntradaOptimizacion, sesion: SesionBD, actual: UsuarioActual):
    """Compara todos los k entre 1 y k_maximo con validación dejando uno fuera."""
    objetivo = entrada.etiquetas if entrada.tarea == "clasificacion" else entrada.objetivo
    resultado = knn.buscar_mejor_k(entrada.variables, entrada.datos, entrada.tarea, objetivo,
                                   entrada.k_maximo, _parametros(entrada))
    return _guardar(sesion, actual, "mejor_k", entrada, resultado)


@ruta.get("/ejemplos/{nombre}", response_model=Respuesta[Ejemplo], summary="Obtener datos de ejemplo")
def ejemplo(nombre: str, _: UsuarioActual):
    """Nombres disponibles: `iris` (clasificación) y `viviendas` (regresión)."""
    datos = obtener_ejemplo(nombre)
    if datos is None:
        raise ErrorAPI(404, "El conjunto de ejemplo no existe")
    return {"mensaje": "Ejemplo obtenido correctamente", "resultados": datos}
