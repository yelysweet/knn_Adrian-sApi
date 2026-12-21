"""Conjuntos de datos de demostración."""

import csv
from pathlib import Path

_CARPETA = Path(__file__).resolve().parent.parent / "ejemplos"

_EJEMPLOS = {
    "iris": {
        "titulo": "Especies de iris",
        "descripcion": "150 flores de tres especies medidas en centímetros (Fisher, 1936).",
        "nuevas_observaciones": [[5.0, 3.4, 1.5, 0.2], [6.0, 2.7, 4.6, 1.4], [6.3, 2.8, 5.0, 1.7]],
    },
    "estudiantes": {
        "titulo": "Aprobación de estudiantes",
        "descripcion": "20 estudiantes ficticios: horas de estudio, asistencia y resultado.",
        "nuevas_observaciones": [[8, 88], [3, 62], [6, 70]],
    },
}


def obtener_ejemplo(nombre: str) -> dict | None:
    if nombre not in _EJEMPLOS:
        return None
    with open(_CARPETA / f"{nombre}.csv", encoding="utf-8", newline="") as archivo:
        encabezado, *filas = csv.reader(archivo)
    return {
        **_EJEMPLOS[nombre], "variables": encabezado[:-1], "nombre_objetivo": encabezado[-1],
        "datos": [[float(v) for v in fila[:-1]] for fila in filas],
        "objetivo": [fila[-1] for fila in filas],
    }
