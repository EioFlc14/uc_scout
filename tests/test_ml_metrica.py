"""Componente de ML del TFM: matriz de indicadores, métrica aprendida de los pares,
validación por recuperación y similaridad por indicadores (§7.2 punto 25)."""
import numpy as np
import pandas as pd
import pytest

from uc_scout.ml import indicadores as IND
from uc_scout.ml import recuperacion as REC
from uc_scout.ml import similaridad as SIM
from uc_scout.ml.metrica import blanqueo, pares


def _largo(X: pd.DataFrame, proveedor='sics', puesto='Central', sentido='mas') -> pd.DataFrame:
    """Matriz ancha (índice jugador, liga, temporada) → formato de *_indicadores.parquet."""
    df = X.stack(future_stack=True).rename('percentil').reset_index()
    df.columns = ['jugador', 'liga', 'temporada', 'indicador', 'percentil']
    return df.assign(puesto=puesto, proveedor=proveedor, sentido=sentido)


def _liga_sintetica(n=120, estables=4, ruidosos=3, ruido=1.5, semilla=0) -> pd.DataFrame:
    """Cada jugador tiene un perfil propio en los indicadores 'estables'; los
    'ruidosos' cambian por completo de un torneo a otro. Dos torneos por jugador."""
    rng = np.random.default_rng(semilla)
    perfil = rng.normal(0, 1, (n, estables))
    filas = []
    for t in ('Apertura', 'Clausura'):
        est = perfil + rng.normal(0, 0.3, perfil.shape)
        ru = rng.normal(0, ruido, (n, ruidosos))
        v = np.hstack([est, ru])
        filas.append(pd.DataFrame(50 + 15 * v, columns=[f'i{k}' for k in range(v.shape[1])],
                                  index=pd.MultiIndex.from_arrays(
                                      [[f'J{j}' for j in range(n)], ['LIGA'] * n, [t] * n],
                                      names=['jugador', 'liga', 'temporada'])))
    return pd.concat(filas).clip(0, 100)


# ------------------------------------------------------------ matriz
def test_matriz_quita_sin_definir_huecos_y_filas_incompletas():
    X = _liga_sintetica(n=20)
    X.loc[('J0', 'LIGA', 'Apertura'), ['i0', 'i1', 'i2']] = np.nan     # 3 de 7 > 25 %
    X['hueco'] = np.nan                                                 # sin dato en todo el puesto
    df = pd.concat([_largo(X), _largo(X[['i0']].rename(columns={'i0': 'estilo'}), sentido='sin_definir')])
    m = IND.construir(df, 'Central')
    assert 'estilo' not in m.X.columns and 'hueco' not in m.X.columns
    assert ('J0', 'LIGA', 'Apertura') not in m.X.index and m.descartados == 1
    assert m.Z.shape == m.X.shape and np.abs(m.Z).max() <= 1


def test_matriz_es_de_un_proveedor():
    X = _liga_sintetica(n=5)
    with pytest.raises(ValueError, match='UN proveedor'):
        IND.construir(pd.concat([_largo(X), _largo(X, proveedor='wyscout')]), 'Central')


def test_union_guarda_las_columnas_de_cada_puesto():
    X = _liga_sintetica(n=10)
    df = pd.concat([_largo(X[['i0', 'i1']]), _largo(X[['i1', 'i2']], puesto='Lateral')])
    u = IND.construir_union(df)
    assert u.columnas == {'Central': ['i0', 'i1'], 'Lateral': ['i1', 'i2']}
    assert list(u.X.columns) == ['i0', 'i1', 'i2'] and len(u.X) == 40
    assert set(u.puesto_id) == {0, 1}


# ------------------------------------------------------------ pares y métrica
def test_pares_mismo_jugador_y_liga_en_otro_torneo():
    c = pd.DataFrame({'jugador': ['A', 'A', 'B', 'A', 'C'],
                      'liga': ['L', 'L', 'L', 'OTRA', 'L'],
                      'temporada': ['Ap', 'Cl', 'Ap', 'Ap', 'Ap']})
    assert sorted(map(tuple, pares(c))) == [(0, 1), (1, 0)]


def test_blanqueo_baja_el_peso_de_lo_que_cambia_entre_torneos():
    m = IND.construir(_largo(_liga_sintetica()), 'Central')
    W = blanqueo(m.Z, pares(m.claves))
    crudo, aprendida = REC.evaluar(m.Z, m.claves), REC.evaluar(m.Z @ W, m.claves)
    assert aprendida['pares'] == crudo['pares'] == 240
    assert aprendida['top1'] > crudo['top1'] + 0.2


def test_blanqueo_sin_pares_falla():
    with pytest.raises(ValueError, match='pares'):
        blanqueo(np.zeros((5, 3)), np.empty((0, 2), int))


# ------------------------------------------------------------ recuperación
def test_recuperacion_perfecta_y_al_azar():
    ap = _liga_sintetica(n=50).xs('Apertura', level='temporada', drop_level=False)
    cl = ap.rename(index={'Apertura': 'Clausura'}, level='temporada')       # mismo jugador, idéntico
    m = IND.construir(_largo(pd.concat([ap, cl])), 'Central')
    assert REC.evaluar(m.Z, m.claves)['top1'] == 1.0
    rng = np.random.default_rng(1)
    azar = REC.evaluar(rng.normal(size=m.Z.shape), m.claves)
    assert azar['top1'] < 0.15 and azar['pares'] == 100


def test_recuperacion_solo_dentro_de_la_liga():
    X = _liga_sintetica(n=10, ruidosos=0)
    otra = X.rename(index={'LIGA': 'OTRA'}, level='liga').rename(index=lambda j: j + 'x', level='jugador')
    m = IND.construir(_largo(pd.concat([X, otra])), 'Central')
    r = REC.rangos(m.Z, m.claves)
    assert len(r) == 40 and r.max() <= 10          # nunca compite con la otra liga


# ------------------------------------------------------------ similaridad
def test_metrica_para_decide_con_validacion():
    m = IND.construir(_largo(_liga_sintetica(n=150)), 'Central')
    W, info = SIM.metrica_para(m)
    assert W is not None and info['top1_metrica'] > info['top1_crudo']
    # sin ruido de torneo no hay nada que aprender: no se usa si no mejora
    m0 = IND.construir(_largo(_liga_sintetica(n=150, ruidosos=0)), 'Central')
    W0, info0 = SIM.metrica_para(m0)
    assert (W0 is None) == (info0['top1_metrica'] <= info0['top1_crudo'])


def test_metrica_para_sin_pares_no_aprende():
    X = _liga_sintetica(n=60).xs('Apertura', level='temporada', drop_level=False)
    W, info = SIM.metrica_para(IND.construir(_largo(X), 'Central'))
    assert W is None and info['pares'] == 0


def test_parecidos_indicadores_no_devuelve_al_propio_jugador():
    m = IND.construir(_largo(_liga_sintetica(n=30)), 'Central')
    ref = ('J3', 'LIGA', 'Apertura')
    par = SIM.parecidos_indicadores(m, ref, n=5)
    assert len(par) == 5 and 'J3' not in set(par.jugador)
    assert par.similaridad.is_monotonic_decreasing
    assert {'coinciden_en', 'sin_dato'} <= set(par.columns)
    con_el = SIM.parecidos_indicadores(m, ref, n=1, W=np.eye(m.X.shape[1]), excluir_mismo_jugador=False)
    assert con_el.jugador.iloc[0] in {'J3'} | set(par.jugador)
    with pytest.raises(KeyError):
        SIM.parecidos_indicadores(m, ('NADIE', 'LIGA', 'Apertura'))


# ------------------------------------------------------------ redes (grupo opcional `ml`)
def test_redes_entrenan_y_dan_la_forma_correcta():
    pytest.importorskip('tensorflow')
    from uc_scout.ml.redes import entrenar_autoencoder, entrenar_contrastiva
    X = _liga_sintetica(n=40)
    m = IND.construir(_largo(X), 'Central')
    ae, enc = entrenar_autoencoder(m.Z, m.M, d=2, epocas=3)
    assert enc.predict(m.Z, verbose=0).shape == (len(m.Z), 2)
    assert ae.predict(m.Z, verbose=0).shape == m.Z.shape
    u = IND.construir_union(pd.concat([_largo(X), _largo(X.rename(index=lambda j: j + 'L', level='jugador'),
                                                              puesto='Lateral')]))
    _, W0, embeber = entrenar_contrastiva(u, np.arange(len(u.X)), epocas=2, paciencia=1)
    E = embeber(np.arange(len(u.X)))
    assert E.shape == (len(u.X), u.X.shape[1]) and np.allclose(np.linalg.norm(E, axis=1), 1, atol=1e-4)
    assert W0.shape == (2, u.X.shape[1], u.X.shape[1])


def test_pesos_del_club_no_los_borra_la_metrica():
    """Con pesos del club la métrica es diagonal: cambiar los pesos cambia los
    parecidos. Con el blanqueo completo no cambiaría nada (2026-12-05)."""
    import numpy as np
    import pandas as pd
    from uc_scout.ml import similaridad as SIM
    from uc_scout.ml.indicadores import MatrizIndicadores
    rng = np.random.default_rng(0)
    n = 120
    idx = pd.MultiIndex.from_tuples([(f'j{i // 2}', 'L', f'2026-{"AC"[i % 2]}') for i in range(n)],
                                    names=['jugador', 'liga', 'temporada'])
    base = rng.uniform(0, 100, size=(n // 2, 4)).repeat(2, axis=0)
    X = pd.DataFrame(np.clip(base + rng.normal(0, 8, size=(n, 4)), 0, 100), index=idx, columns=list('abcd'))
    m = MatrizIndicadores('sics', 'Central', X, 0)
    pa = pd.Series([1, 0, 0, 0], index=list('abcd'), dtype=float)
    pb = pd.Series([0, 0, 0, 1], index=list('abcd'), dtype=float)
    Wa, _ = SIM.metrica_para(m, pesos=pa)
    Wb, _ = SIM.metrica_para(m, pesos=pb)
    ref = idx[0]
    ra = SIM.parecidos_indicadores(m, ref, n=5, W=Wa, pesos=pa).jugador.tolist()
    rb = SIM.parecidos_indicadores(m, ref, n=5, W=Wb, pesos=pb).jugador.tolist()
    assert ra != rb
    if Wa is not None:
        assert np.allclose(Wa, np.diag(np.diag(Wa)))      # diagonal
    # pesos de indicador: el del criterio repartido entre sus indicadores
    ind = pd.DataFrame({'puesto': 'Central', 'criterio_id': ['C1', 'C1', 'C2'], 'indicador': ['a', 'b', 'c']})
    w = SIM.pesos_indicadores(ind, 'Central', pd.Series({'C1': 0.6, 'C2': 0.4}), ['a', 'b', 'c', 'd'])
    assert w.round(2).tolist() == [0.3, 0.3, 0.4, 0.0]
