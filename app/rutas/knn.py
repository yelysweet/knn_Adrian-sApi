"""Ejecución del análisis KNN."""

from fastapi import APIRouter

from app.errores import ErrorAPI
from app.esquemas import AnalisisEjecutado, Ejemplo, EntradaClasificacion, Respuesta, ResultadoClasificacion
from app.modelos import Analisis
from app.seguridad import SesionBD, UsuarioActual
from app.servicios import knn
from app.servicios.ejemplos import obtener_ejemplo

ruta = APIRouter(prefix="/knn", tags=["Análisis KNN"])


@ruta.post("/clasificacion", status_code=201, summary="Clasificar observaciones",
           response_model=Respuesta[AnalisisEjecutado[ResultadoClasificacion]])
def clasificacion(entrada: EntradaClasificacion, sesion: SesionBD, actual: UsuarioActual):
    """Asigna una clase a cada observación nueva según la clase que más se repite entre sus k vecinos más cercanos."""
    resultado = knn.clasificar(entrada.datos, entrada.etiquetas, entrada.nuevas_observaciones, entrada.k)

    registro = Analisis(
        usuario_id=actual.id, nombre=entrada.nombre, tipo="clasificacion", parametros={"k": entrada.k},
        datos=entrada.model_dump(include={"variables", "datos", "etiquetas", "nuevas_observaciones"}),
        resultados=resultado,
    )
    sesion.add(registro)
    sesion.commit()
    return {"mensaje": "Análisis realizado correctamente", "resultados": {
        "analisis_id": registro.id, "ejecutado_en": registro.ejecutado_en, "resultado": resultado}}


@ruta.get("/ejemplos/{nombre}", response_model=Respuesta[Ejemplo], summary="Obtener datos de ejemplo")
def ejemplo(nombre: str, _: UsuarioActual):
    """Nombres disponibles: `iris` y `estudiantes`."""
    datos = obtener_ejemplo(nombre)
    if datos is None:
        raise ErrorAPI(404, "El conjunto de ejemplo no existe")
    return {"mensaje": "Ejemplo obtenido correctamente", "resultados": datos}
