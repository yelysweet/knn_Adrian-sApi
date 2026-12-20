"""El algoritmo propio debe coincidir con scikit-learn."""

import numpy as np
import pytest
from sklearn.model_selection import LeaveOneOut, cross_val_predict
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.servicios.knn import Parametros, buscar_mejor_k, calcular_distancias, clasificar, predecir_valor, votar

METRICAS = {"euclidiana": ("euclidean", None), "manhattan": ("manhattan", None),
            "chebyshev": ("chebyshev", None), "minkowski": ("minkowski", 3)}
PESOS = {"uniforme": "uniform", "distancia": "distance"}


def _datos():
    r = np.random.default_rng(1)
    X = r.normal(size=(80, 4)) * [1, 10, 100, 0.1]
    return X, r.normal(size=(15, 4)) * [1, 10, 100, 0.1], X @ [1, .1, .01, 10] + r.normal(size=80) * .3


def _sk(clase, metrica, ponderacion, k, estandarizar):
    nombre, p = METRICAS[metrica]
    modelo = clase(k, metric=nombre, weights=PESOS[ponderacion], algorithm="brute", **({"p": p} if p else {}))
    return make_pipeline(StandardScaler(), modelo) if estandarizar else modelo


@pytest.mark.parametrize("estandarizar", [True, False])
@pytest.mark.parametrize("ponderacion", PESOS)
@pytest.mark.parametrize("metrica", METRICAS)
def test_coincide_con_scikit_learn(metrica, ponderacion, estandarizar):
    X, nuevas, y = _datos()
    etiquetas = ["alto" if v > 0 else "bajo" for v in y]
    par = Parametros(metrica, 3, ponderacion, estandarizar)
    variables, k = list("abcd"), 5

    propio = clasificar(variables, X.tolist(), etiquetas, nuevas.tolist(), k, par)
    ref = _sk(KNeighborsClassifier, metrica, ponderacion, k, estandarizar)
    loo = cross_val_predict(ref, X, etiquetas, cv=LeaveOneOut())
    ref.fit(X, etiquetas)
    assert [p["prediccion"] for p in propio["predicciones"]] == list(ref.predict(nuevas))
    np.testing.assert_allclose([p["proporciones"]["alto"] for p in propio["predicciones"]],
                               ref.predict_proba(nuevas)[:, 0])
    assert propio["evaluacion"]["exactitud"] == pytest.approx(np.mean(loo == np.array(etiquetas)))

    propio = predecir_valor(variables, X.tolist(), y.tolist(), nuevas.tolist(), k, par)
    ref = _sk(KNeighborsRegressor, metrica, ponderacion, k, estandarizar)
    loo = cross_val_predict(ref, X, y, cv=LeaveOneOut())
    np.testing.assert_allclose([p["prediccion"] for p in propio["predicciones"]], ref.fit(X, y).predict(nuevas))
    assert propio["evaluacion"]["rmse"] == pytest.approx(np.sqrt(np.mean((loo - y) ** 2)))


def test_distancias_calculadas_a_mano():
    X, q = np.array([[3.0, 4.0]]), np.zeros(2)
    assert calcular_distancias(X, q, "euclidiana", 3)[0] == 5
    assert calcular_distancias(X, q, "manhattan", 3)[0] == 7
    assert calcular_distancias(X, q, "chebyshev", 3)[0] == 4
    assert calcular_distancias(X, q, "minkowski", 3)[0] == pytest.approx(91 ** (1 / 3))


def test_empate_lo_gana_la_clase_mas_cercana():
    ganadora, _ = votar(np.array([1, 0, 0, 1]), np.array([.1, .5, .6, .7]), np.full(4, .25), 2)
    assert ganadora == 1


def test_vecino_identico_con_peso_por_distancia():
    r = predecir_valor(["x"], [[1], [2], [3], [4], [5]], [10, 20, 30, 40, 50], [[3]], 3,
                       Parametros(ponderacion="distancia"))
    assert r["predicciones"][0]["prediccion"] == 30


def test_mejor_k_coincide_con_evaluar_cada_k():
    X, nuevas, y = _datos()
    r = buscar_mejor_k(list("abcd"), X.tolist(), "regresion", y.tolist(), 10, Parametros())
    for fila in r["puntajes"]:
        unico = predecir_valor(list("abcd"), X.tolist(), y.tolist(), nuevas.tolist(), fila["k"], Parametros())
        assert fila["puntaje"] == pytest.approx(unico["evaluacion"]["rmse"])
    assert r["mejor_puntaje"] == min(f["puntaje"] for f in r["puntajes"])


def test_variable_y_objetivo_constantes():
    r = predecir_valor(["x", "c"], [[i, 0.1] for i in range(6)], [5] * 6, [[2, 0.1]], 2, Parametros())
    assert r["predicciones"][0]["prediccion"] == 5
    assert r["evaluacion"]["r2"] is None and len(r["advertencias"]) == 2
