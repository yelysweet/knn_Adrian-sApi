"""Conjuntos de datos de demostración."""

import csv
from pathlib import Path

_CARPETA = Path(__file__).resolve().parent.parent / "ejemplos"

_EJEMPLOS = {
    "iris": {
        "titulo": "Especies de iris", "tarea": "clasificacion",
        "descripcion": "150 flores de tres especies medidas en centímetros (Fisher, 1936).",
        "nuevas_observaciones": [[5.0, 3.4, 1.5, 0.2], [6.0, 2.7, 4.6, 1.4], [6.3, 2.8, 5.0, 1.7]],
    },
    "viviendas": {
        "titulo": "Precio de viviendas", "tarea": "regresion",
        "descripcion": "60 viviendas ficticias, generadas para demostrar la regresión.",
        "nuevas_observaciones": [[85, 3, 8, 4.5], [150, 4, 2, 2.0]],
    },
}


def obtener_ejemplo(nombre: str) -> dict | None:
    if nombre not in _EJEMPLOS:
        return None
    info = _EJEMPLOS[nombre]
    with open(_CARPETA / f"{nombre}.csv", encoding="utf-8", newline="") as archivo:
        encabezado, *filas = csv.reader(archivo)
    convertir = str if info["tarea"] == "clasificacion" else float
    return {
        **info, "variables": encabezado[:-1], "nombre_objetivo": encabezado[-1],
        "datos": [[float(v) for v in fila[:-1]] for fila in filas],
        "objetivo": [convertir(fila[-1]) for fila in filas],
    }
