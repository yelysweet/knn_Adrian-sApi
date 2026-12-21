"""El algoritmo propio debe coincidir con scikit-learn y con cálculos hechos a mano."""

import numpy as np
import pytest
from sklearn.model_selection import LeaveOneOut, cross_val_predict
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler

from app.servicios.knn import clasificar, estandarizar, vecinos_mas_cercanos, votar


def _datos():
    r = np.random.default_rng(1)
    X = r.normal(size=(80, 4)) * [1, 10, 100, 0.1]
    nuevas = r.normal(size=(15, 4)) * [1, 10, 100, 0.1]
    etiquetas = ["alto" if v > 0 else "bajo" for v in X @ [1, .1, .01, 10] + r.normal(size=80) * .3]
    return X, nuevas, etiquetas


@pytest.mark.parametrize("k", [1, 3, 5, 9])
def test_coincide_con_scikit_learn(k):
    X, nuevas, etiquetas = _datos()
    propio = clasificar(X.tolist(), etiquetas, nuevas.tolist(), k)

    escalador = StandardScaler().fit(X)
    modelo = KNeighborsClassifier(k, algorithm="brute").fit(escalador.transform(X), etiquetas)
    assert [p["prediccion"] for p in propio["predicciones"]] == list(modelo.predict(escalador.transform(nuevas)))

    de_scikit = cross_val_predict(KNeighborsClassifier(k, algorithm="brute"), escalador.transform(X),
                                  etiquetas, cv=LeaveOneOut())
    assert propio["exactitud"] == pytest.approx(np.mean(de_scikit == np.array(etiquetas)))


def test_distancia_euclidiana_a_mano():
    posiciones, distancias = vecinos_mas_cercanos(np.array([[3.0, 4.0], [1.0, 0.0]]), np.zeros(2), 2)
    assert list(posiciones) == [1, 0]
    assert list(distancias) == [1, 5]


def test_estandarizar_deja_media_cero_y_desviacion_uno():
    X = np.array([[1.0, 10.0], [2.0, 20.0], [3.0, 30.0]])
    Z, _ = estandarizar(X, X)
    np.testing.assert_allclose(Z.mean(axis=0), 0, atol=1e-12)
    np.testing.assert_allclose(Z.std(axis=0), 1)


def test_gana_la_clase_que_mas_se_repite():
    clase, votos = votar(["a", "b", "b"])
    assert clase == "b" and votos == {"a": 1, "b": 2}


def test_en_un_empate_gana_la_clase_del_vecino_mas_cercano():
    assert votar(["b", "a", "a", "b"])[0] == "b"


def test_variable_constante_no_rompe_el_calculo():
    datos = [[i, 0.5] for i in range(6)]
    r = clasificar(datos, ["a", "a", "a", "b", "b", "b"], [[1, 0.5], [5, 0.5]], 3)
    assert [p["prediccion"] for p in r["predicciones"]] == ["a", "b"]
