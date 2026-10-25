"""Componente de ML, opción B (§5.20). Sin datos reales suficientes, se prueba
con estructura SEMBRADA: si hay tres arquetipos conocidos, el método tiene que
encontrarlos; si solo hay ruido, tiene que decir que no hay estructura."""
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import adjusted_rand_score

from uc_scout.ml import arquetipos, matriz, similaridad

CRIT = [f'CB_{i:03d}' for i in range(1, 11)]


def criterios_largos(scores: np.ndarray, proveedor='sics', puesto='Central', no_mide=('CB_099',)):
    filas = []
    for j, fila in enumerate(scores):
        for c, s in zip(CRIT, fila):
            filas.append({'jugador': f'J{j:03d}', 'liga': 'L', 'temporada': '2026', 'puesto': puesto,
                          'criterio_id': c, 'score': s, 'estado': 'medido' if pd.notna(s) else 'sin_dato',
                          'proveedor': proveedor})
        for c in no_mide:
            filas.append({'jugador': f'J{j:03d}', 'liga': 'L', 'temporada': '2026', 'puesto': puesto,
                          'criterio_id': c, 'score': np.nan, 'estado': 'no_mide', 'proveedor': proveedor})
    return pd.DataFrame(filas)


def sembrado(n_por=30, ruido=8, semilla=0):
    rng = np.random.default_rng(semilla)
    centros = np.array([[85] * 5 + [30] * 5, [30] * 5 + [85] * 5, [50, 85, 30] * 3 + [50]])
    verdad = np.repeat(np.arange(3), n_por)
    X = np.clip(centros[verdad] + rng.normal(0, ruido, (len(verdad), 10)), 0, 100)
    return X, verdad


def test_matriz_un_proveedor_y_sin_no_mide():
    X, _ = sembrado()
    m = matriz.construir(criterios_largos(X), 'Central')
    assert list(m.X.columns) == CRIT                      # el no_mide no es columna
    mezcla = pd.concat([criterios_largos(X), criterios_largos(X, proveedor='wyscout')])
    with pytest.raises(ValueError, match='UN proveedor'):
        matriz.construir(mezcla, 'Central')


def test_criterios_identicos_se_colapsan():
    X, _ = sembrado()
    X[:, 9] = X[:, 8]                                     # CB_010 idéntico a CB_009
    m = matriz.construir(criterios_largos(X), 'Central')
    assert m.duplicados == {'CB_010': 'CB_009'} and 'CB_010' not in m.X


def test_imputacion_y_descarte():
    X, _ = sembrado()
    X[0, :2] = np.nan                                     # 20 %: se imputa
    X[1, :5] = np.nan                                     # 50 %: se descarta
    m = matriz.construir(criterios_largos(X), 'Central')
    assert m.imputados.loc[('J000', 'L', '2026')].sum() == 2
    assert m.X.loc[('J000', 'L', '2026'), 'CB_001'] == 50
    assert ('J001', 'L', '2026') in m.descartados


def test_recupera_arquetipos_sembrados():
    X, verdad = sembrado()
    m = matriz.construir(criterios_largos(X), 'Central')
    a = arquetipos.ajustar(m)
    assert a.k == 3 and a.con_estructura
    assert adjusted_rand_score(verdad, a.etiquetas.values) > 0.9
    v = arquetipos.validar(m, a)
    assert v['estabilidad_ari'] > 0.9 and v['fiable']
    d = a.describir()
    assert len(d) == 3 and d.destaca_en.str.len().gt(0).all()


def test_sobre_ruido_dice_que_no_hay_estructura():
    rng = np.random.default_rng(1)
    X = rng.uniform(0, 100, (90, 10))
    a = arquetipos.ajustar(matriz.construir(criterios_largos(X), 'Central'))
    assert not a.con_estructura


def test_el_nivel_no_es_un_arquetipo():
    """Misma forma, distinto nivel: buenos y flojos en todo NO son dos arquetipos."""
    rng = np.random.default_rng(3)
    forma = np.array([10, -10] * 5, dtype=float)
    nivel = np.r_[np.full(45, 75.0), np.full(45, 30.0)]
    X = np.clip(nivel[:, None] + forma + rng.normal(0, 6, (90, 10)), 0, 100)
    m = matriz.construir(criterios_largos(X), 'Central')
    a = arquetipos.ajustar(m)
    assert not arquetipos.validar(m, a)['fiable']


def test_un_eje_continuo_no_es_un_arquetipo():
    """Un factor continuo dominante (como Despejes repetido en varios criterios)
    se corta en dos de forma estable; la referencia nula lo descarta."""
    rng = np.random.default_rng(4)
    f = rng.normal(0, 1, 90)
    carga = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0, 0], dtype=float)
    X = np.clip(50 + 25 * np.outer(f, carga) + rng.normal(0, 5, (90, 10)), 0, 100)
    m = matriz.construir(criterios_largos(X), 'Central')
    v = arquetipos.validar(m, arquetipos.ajustar(m))
    assert not v['fiable'] and v['silueta'] <= v['silueta_nula_p95']


def test_el_mas_parecido_es_su_gemelo():
    X, _ = sembrado()
    rng = np.random.default_rng(2)
    gemelo = np.clip(X[5] + rng.normal(0, 2, 10), 0, 100)
    m = matriz.construir(criterios_largos(np.vstack([X, gemelo])), 'Central')
    p = similaridad.parecidos(m, ('J005', 'L', '2026'), n=5)
    assert p.jugador.iloc[0] == f'J{len(X):03d}'
    assert p.similaridad.is_monotonic_decreasing
    assert p.similaridad.iloc[0] > 0.95


def test_parecidos_ponderados_por_perfil():
    """Con todo el peso en CB_001-CB_005, dos jugadores que solo coinciden ahí
    son muy parecidos aunque difieran en el resto."""
    base = np.full((3, 10), 50.0)
    base[0, :5], base[0, 5:] = 90, 90
    base[1, :5], base[1, 5:] = 90, 10                     # igual en 1-5, opuesto en 6-10
    base[2, :5], base[2, 5:] = 10, 90                     # opuesto en 1-5, igual en 6-10
    m = matriz.construir(criterios_largos(base), 'Central')
    w = pd.Series([1.0] * 5 + [0.0] * 5, index=CRIT)
    p = similaridad.parecidos(m, ('J000', 'L', '2026'), n=2, pesos=w)
    assert p.jugador.iloc[0] == 'J001'
    sin = similaridad.parecidos(m, ('J000', 'L', '2026'), n=2)
    assert sin.similaridad.abs().max() < 0.01             # sin pesos, ninguno se parece


def test_criterio_sin_dato_en_todo_el_puesto_sale_de_la_matriz():
    # liga con CSV de temporada y sin JSON: los criterios de derivadas no tienen dato en nadie
    X, _ = sembrado()
    X[:, :3] = np.nan                                     # 30 % por jugador: descartaría a todos
    m = matriz.construir(criterios_largos(X), 'Central')
    assert m.sin_dato == CRIT[:3]
    assert list(m.X.columns) == CRIT[3:] and len(m.X) == len(X) and not m.descartados
