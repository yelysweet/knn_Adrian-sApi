"""Algoritmo de K vecinos más cercanos (KNN) para clasificar, hecho con NumPy.

Pasos para cada observación nueva:
  1. Estandarizar las variables (media 0 y desviación 1) para que ninguna pese más por tener números grandes.
  2. Calcular la distancia euclidiana a cada observación conocida.
  3. Quedarse con las k observaciones más cercanas (los vecinos).
  4. La clase que más se repite entre los vecinos es la predicción.

Para medir qué tan bien funciona, cada observación conocida se clasifica usando
solo las demás, y se cuenta cuántas veces acierta (exactitud).
"""

from collections import Counter

import numpy as np

from app.errores import ErrorProcesamiento


def estandarizar(X: np.ndarray, nuevas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Estandariza los datos conocidos y las observaciones nuevas con la media y desviación de los conocidos."""
    media = X.mean(axis=0)
    desviacion = X.std(axis=0)
    desviacion[desviacion == 0] = 1      # una variable constante no se puede dividir entre cero
    return (X - media) / desviacion, (nuevas - media) / desviacion


def vecinos_mas_cercanos(X: np.ndarray, punto: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
    """Posiciones y distancias de las k observaciones más cercanas, de la más cercana a la más lejana."""
    distancias = np.sqrt(((X - punto) ** 2).sum(axis=1))
    if not np.all(np.isfinite(distancias)):
        raise ErrorProcesamiento("El cálculo produjo valores no finitos; revise la escala de los datos")
    posiciones = np.argsort(distancias, kind="stable")[:k]      # si hay empate, va primero la fila que aparece antes
    return posiciones, distancias[posiciones]


def votar(clases_vecinos: list[str]) -> tuple[str, dict[str, int]]:
    """Clase ganadora y votos de cada clase. En un empate gana la clase del vecino más cercano."""
    votos = Counter(clases_vecinos)
    maximo = max(votos.values())
    empatadas = {clase for clase, cantidad in votos.items() if cantidad == maximo}
    ganadora = next(clase for clase in clases_vecinos if clase in empatadas)
    return ganadora, dict(votos)


def calcular_exactitud(X: np.ndarray, etiquetas: list[str], k: int) -> float:
    """Proporción de observaciones que se clasifican bien usando solo las demás."""
    aciertos = 0
    for i in range(len(X)):
        otras = np.delete(np.arange(len(X)), i)
        posiciones, _ = vecinos_mas_cercanos(X[otras], X[i], k)
        prediccion, _ = votar([etiquetas[j] for j in otras[posiciones]])
        aciertos += prediccion == etiquetas[i]
    return aciertos / len(X)


def clasificar(datos: list[list[float]], etiquetas: list[str], nuevas: list[list[float]], k: int) -> dict:
    """Clasifica cada observación nueva y estima la exactitud del modelo."""
    X, Z = estandarizar(np.array(datos, dtype=float), np.array(nuevas, dtype=float))

    predicciones = []
    for numero, (original, punto) in enumerate(zip(nuevas, Z), 1):
        posiciones, distancias = vecinos_mas_cercanos(X, punto, k)
        clase, votos = votar([etiquetas[j] for j in posiciones])
        predicciones.append({
            "observacion": numero, "valores": original, "prediccion": clase, "votos": votos,
            "vecinos": [{"observacion": int(j) + 1, "distancia": float(d), "clase": etiquetas[j]}
                        for j, d in zip(posiciones, distancias)],
        })

    exactitud = calcular_exactitud(X, etiquetas, k)
    conclusion = (f"Con k = {k}, el modelo acierta el {exactitud:.1%} de las observaciones conocidas "
                  "al clasificar cada una usando solo las demás.")
    return {"predicciones": predicciones, "exactitud": exactitud, "conclusion": conclusion}
