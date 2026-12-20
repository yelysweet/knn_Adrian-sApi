"""Algoritmo de K vecinos más cercanos, implementado con NumPy.

Pasos para cada observación nueva:
  1. Estandarizar con la media y la desviación de los datos conocidos.
  2. Medir la distancia a todas las observaciones conocidas.
  3. Ordenar y quedarse con las k más próximas.
  4. Votar (clasificación) o promediar (regresión) con los pesos de los vecinos.

La calidad se estima con validación "dejando uno fuera": cada observación se
predice usando solo las demás, y se compara la predicción con su valor real.
"""

from dataclasses import dataclass

import numpy as np

from app.errores import ErrorProcesamiento

METODO_EVALUACION = "Validación cruzada dejando uno fuera"
DISTANCIA_CERO = 1e-12


@dataclass(frozen=True)
class Parametros:
    metrica: str = "euclidiana"
    p: float = 3
    ponderacion: str = "uniforme"
    estandarizar: bool = True


# --- Piezas del algoritmo -------------------------------------------------

def calcular_escala(X: np.ndarray, estandarizar: bool) -> tuple[np.ndarray, np.ndarray]:
    """Media y desviación de cada columna (0 y 1 si no se estandariza)."""
    if not estandarizar:
        return np.zeros(X.shape[1]), np.ones(X.shape[1])
    desviacion = X.std(axis=0)
    # Una variable constante no aporta información: se evita dividir entre cero.
    desviacion[np.ptp(X, axis=0) == 0] = 1.0
    return X.mean(axis=0), desviacion


def calcular_distancias(X: np.ndarray, punto: np.ndarray, metrica: str, p: float) -> np.ndarray:
    """Distancia de un punto a cada fila de X."""
    diferencias = np.abs(X - punto)
    if metrica == "euclidiana":
        return np.sqrt((diferencias ** 2).sum(axis=1))
    if metrica == "manhattan":
        return diferencias.sum(axis=1)
    if metrica == "chebyshev":
        return diferencias.max(axis=1)
    if metrica == "minkowski":
        return (diferencias ** p).sum(axis=1) ** (1 / p)
    raise ErrorProcesamiento(f"Métrica desconocida: {metrica}")


def ordenar_vecinos(X: np.ndarray, punto: np.ndarray, cantidad: int,
                    par: Parametros) -> tuple[np.ndarray, np.ndarray]:
    """Índices y distancias de los vecinos más próximos, del más cercano al más lejano."""
    media, desviacion = calcular_escala(X, par.estandarizar)
    distancias = calcular_distancias((X - media) / desviacion, (punto - media) / desviacion,
                                     par.metrica, par.p)
    # Orden estable: si dos distancias empatan, va primero la fila que aparece antes.
    indices = np.argsort(distancias, kind="stable")[:cantidad]
    return indices, distancias[indices]


def calcular_pesos(distancias: np.ndarray, ponderacion: str) -> np.ndarray:
    """Pesos que suman 1. Con 'distancia', cada vecino pesa 1/d."""
    if ponderacion == "uniforme":
        pesos = np.ones(len(distancias))
    else:
        coincidentes = distancias < DISTANCIA_CERO
        # Si algún vecino coincide con el punto, 1/d sería infinito: deciden solo los coincidentes.
        pesos = coincidentes.astype(float) if coincidentes.any() else 1 / distancias
    return pesos / pesos.sum()


def votar(clases_vecinos: np.ndarray, distancias: np.ndarray, pesos: np.ndarray,
          n_clases: int) -> tuple[int, np.ndarray]:
    """Clase ganadora y proporción de voto de cada clase.

    Si hay empate gana la clase cuyos vecinos están, en promedio, más cerca.
    """
    votos = np.bincount(clases_vecinos, weights=pesos, minlength=n_clases)
    empatadas = np.flatnonzero(np.isclose(votos, votos.max()))
    if len(empatadas) > 1:
        cercania = [distancias[clases_vecinos == c].mean() for c in empatadas]
        return int(empatadas[int(np.argmin(cercania))]), votos
    return int(empatadas[0]), votos


# --- Validación dejando uno fuera --------------------------------------------

def vecinos_dejando_uno_fuera(X: np.ndarray, cantidad: int,
                              par: Parametros) -> list[tuple[np.ndarray, np.ndarray]]:
    """Para cada fila, sus vecinos entre las demás. La escala también se calcula sin ella."""
    filas = np.arange(len(X))
    resultado = []
    for i in filas:
        resto = np.delete(filas, i)
        indices, distancias = ordenar_vecinos(X[resto], X[i], cantidad, par)
        resultado.append((resto[indices], distancias))
    return resultado


def _clases_predichas(vecinos, codigos, n_clases, k, par) -> np.ndarray:
    return np.array([
        votar(codigos[ind[:k]], dist[:k], calcular_pesos(dist[:k], par.ponderacion), n_clases)[0]
        for ind, dist in vecinos
    ])


def _valores_predichos(vecinos, y, k, par) -> np.ndarray:
    return np.array([y[ind[:k]] @ calcular_pesos(dist[:k], par.ponderacion) for ind, dist in vecinos])


def _rmse(y: np.ndarray, estimado: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y - estimado) ** 2)))


def _evaluar_clasificacion(codigos, predichos, clases) -> dict:
    n = len(clases)
    matriz = np.zeros((n, n), dtype=int)
    np.add.at(matriz, (codigos, predichos), 1)
    por_clase = []
    for i, clase in enumerate(clases):
        aciertos, reales, asignados = matriz[i, i], matriz[i].sum(), matriz[:, i].sum()
        precision = aciertos / asignados if asignados else 0.0
        sensibilidad = aciertos / reales
        suma = precision + sensibilidad
        por_clase.append({
            "clase": clase, "precision": float(precision), "sensibilidad": float(sensibilidad),
            "f1": float(2 * precision * sensibilidad / suma) if suma else 0.0, "cantidad": int(reales),
        })
    return {
        "metodo": METODO_EVALUACION,
        "exactitud": float(np.trace(matriz) / len(codigos)),
        "exactitud_referencia": float(np.bincount(codigos).max() / len(codigos)),
        "clases": clases, "matriz_confusion": matriz.tolist(), "por_clase": por_clase,
    }


def _evaluar_regresion(y, estimado) -> dict:
    variacion_total = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - float(((y - estimado) ** 2).sum()) / variacion_total if np.ptp(y) > 0 else None
    return {"metodo": METODO_EVALUACION, "mae": float(np.abs(y - estimado).mean()),
            "rmse": _rmse(y, estimado), "r2": r2}


# --- Funciones que usa la API --------------------------------------------------

def _preparar(variables, datos, par) -> tuple[np.ndarray, dict, list[str]]:
    X = np.array(datos, dtype=float)
    constantes = [v for v, rango in zip(variables, np.ptp(X, axis=0)) if rango == 0]
    advertencias = []
    if constantes:
        advertencias.append("Variables sin variación, no ayudan a distinguir observaciones: "
                            + ", ".join(constantes) + ".")
    modelo = {"observaciones": len(X), "variables": variables,
              "medias": X.mean(axis=0).tolist(), "desviaciones": X.std(axis=0).tolist()}
    return X, modelo, advertencias


def _codificar(etiquetas: list[str]) -> tuple[list[str], np.ndarray]:
    clases = sorted(set(etiquetas))
    posicion = {c: i for i, c in enumerate(clases)}
    return clases, np.array([posicion[e] for e in etiquetas])


def _listar_vecinos(indices, distancias, pesos, valores) -> list[dict]:
    return [{"observacion": int(i) + 1, "distancia": float(d), "peso": float(w), "valor": valores[i]}
            for i, d, w in zip(indices, distancias, pesos)]


def _comprobar_finito(*valores) -> None:
    if not all(v is None or np.all(np.isfinite(v)) for v in valores):
        raise ErrorProcesamiento("El cálculo produjo valores no finitos; revise la escala de los datos")


def clasificar(variables, datos, etiquetas, nuevas, k: int, par: Parametros) -> dict:
    X, modelo, advertencias = _preparar(variables, datos, par)
    clases, codigos = _codificar(etiquetas)

    predicciones = []
    for n, fila in enumerate(nuevas, 1):
        indices, distancias = ordenar_vecinos(X, np.array(fila, dtype=float), k, par)
        _comprobar_finito(distancias)
        pesos = calcular_pesos(distancias, par.ponderacion)
        ganadora, votos = votar(codigos[indices], distancias, pesos, len(clases))
        predicciones.append({
            "observacion": n, "valores": fila, "prediccion": clases[ganadora],
            "proporciones": {c: float(v) for c, v in zip(clases, votos)},
            "vecinos": _listar_vecinos(indices, distancias, pesos, etiquetas),
        })

    vecinos = vecinos_dejando_uno_fuera(X, k, par)
    evaluacion = _evaluar_clasificacion(
        codigos, _clases_predichas(vecinos, codigos, len(clases), k, par), clases)

    unicas = [c for c, n in zip(clases, np.bincount(codigos)) if n == 1]
    if unicas:
        advertencias.append("Clases con una sola observación, imposibles de evaluar: "
                            + ", ".join(unicas) + ".")
    exactitud, referencia = evaluacion["exactitud"], evaluacion["exactitud_referencia"]
    comparacion = ("supera" if exactitud > referencia else
                   "iguala" if exactitud == referencia else "no supera")
    conclusion = (f"Con k = {k}, el modelo acierta el {exactitud:.1%} de las observaciones conocidas "
                  f"al predecir cada una a partir de las demás. Esto {comparacion} el {referencia:.1%} "
                  "que se obtendría respondiendo siempre la clase más frecuente.")
    return {"modelo": modelo, "predicciones": predicciones, "evaluacion": evaluacion,
            "conclusion": conclusion, "advertencias": advertencias}


def predecir_valor(variables, datos, objetivo, nuevas, k: int, par: Parametros) -> dict:
    X, modelo, advertencias = _preparar(variables, datos, par)
    y = np.array(objetivo, dtype=float)

    predicciones = []
    for n, fila in enumerate(nuevas, 1):
        indices, distancias = ordenar_vecinos(X, np.array(fila, dtype=float), k, par)
        _comprobar_finito(distancias)
        pesos = calcular_pesos(distancias, par.ponderacion)
        predicciones.append({
            "observacion": n, "valores": fila, "prediccion": float(y[indices] @ pesos),
            "vecinos": _listar_vecinos(indices, distancias, pesos, objetivo),
        })

    evaluacion = _evaluar_regresion(
        y, _valores_predichos(vecinos_dejando_uno_fuera(X, k, par), y, k, par))
    _comprobar_finito(evaluacion["mae"], evaluacion["rmse"], evaluacion["r2"])

    conclusion = (f"Con k = {k}, la predicción se aleja del valor real {evaluacion['mae']:.4g} unidades "
                  "en promedio (MAE).")
    if evaluacion["r2"] is None:
        advertencias.append("El objetivo no varía, por lo que R² no está definido.")
    elif evaluacion["r2"] > 0:
        conclusion += f" El modelo explica el {evaluacion['r2']:.1%} de la variación del objetivo (R²)."
    else:
        conclusion += " R² no es positivo: predice igual o peor que usar siempre el promedio."
    return {"modelo": modelo, "predicciones": predicciones, "evaluacion": evaluacion,
            "conclusion": conclusion, "advertencias": advertencias}


def buscar_mejor_k(variables, datos, tarea: str, objetivo, k_maximo: int, par: Parametros) -> dict:
    """Evalúa k = 1..k_maximo. Los vecinos se ordenan una sola vez y se reutilizan."""
    X, modelo, advertencias = _preparar(variables, datos, par)
    vecinos = vecinos_dejando_uno_fuera(X, k_maximo, par)

    puntajes = []
    if tarea == "clasificacion":
        criterio = "exactitud"
        clases, codigos = _codificar(objetivo)
        for k in range(1, k_maximo + 1):
            predichos = _clases_predichas(vecinos, codigos, len(clases), k, par)
            puntajes.append(float(np.mean(predichos == codigos)))
        mejor = int(np.argmax(puntajes))   # ante un empate, el k más pequeño
    else:
        criterio = "rmse"
        y = np.array(objetivo, dtype=float)
        puntajes = [_rmse(y, _valores_predichos(vecinos, y, k, par)) for k in range(1, k_maximo + 1)]
        _comprobar_finito(puntajes)
        mejor = int(np.argmin(puntajes))

    texto = (f"mayor exactitud ({puntajes[mejor]:.1%})" if tarea == "clasificacion"
             else f"menor error cuadrático medio (RMSE = {puntajes[mejor]:.4g})")
    empates = [i + 1 for i, v in enumerate(puntajes) if i != mejor and np.isclose(v, puntajes[mejor])]
    conclusion = f"Entre k = 1 y k = {k_maximo}, el valor con {texto} es k = {mejor + 1}."
    if empates:
        conclusion += " Empata con k = " + ", ".join(map(str, empates)) + "; se elige el menor."
    return {"modelo": modelo, "tarea": tarea, "criterio": criterio, "mejor_k": mejor + 1,
            "mejor_puntaje": puntajes[mejor],
            "puntajes": [{"k": i + 1, "puntaje": v} for i, v in enumerate(puntajes)],
            "conclusion": conclusion, "advertencias": advertencias}
