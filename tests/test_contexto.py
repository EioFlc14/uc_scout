"""Ajuste por liga y equipo (§5.4, §5.7): la mecánica, con factores de prueba.
Los factores reales los pone el club en config/pesos_contexto.yaml."""
import pandas as pd
import pytest

from uc_scout.scoring import contexto

CFG = {'referencia': 'Ecuador Serie A',
       'ligas': {'Ecuador Serie A': {'factor': 1.0, 'alias': {'sics': ['LIGAPRO SERIE A']}},
                 'Ecuador Serie B': {'factor': 0.8, 'alias': {'sics': ['LIGAPRO SERIE B']}},
                 'Uruguay Primera': {'factor': None, 'alias': {'sics': ['Uruguay Primera División']}}},
       'equipos': {'Universidad Católica': {'factor': 1.1, 'alias': {'sics': ['UNIVERSIDAD CATOLICA']}}}}

PERF = pd.DataFrame({'jugador': ['a', 'b', 'c', 'd'], 'puntos': [80.0, 90.0, 70.0, 60.0],
                     'liga': ['LIGAPRO SERIE A', 'ligapro serie b', 'Uruguay Primera División', 'Otra Liga']})
EQ = pd.Series({'a': 'Universidad Católica', 'b': 'Otro FC'})


def test_formula_y_factores():
    r = contexto.ajustar(PERF, 'sics', EQ, cfg=CFG).set_index('jugador')
    assert r.loc['a', 'puntos_ajustados'] == pytest.approx(80 * 1.0 * 1.1)    # liga ref + equipo
    assert r.loc['b', 'puntos_ajustados'] == pytest.approx(90 * 0.8)          # alias sin distinguir mayúsculas
    assert pd.isna(r.loc['b', 'factor_equipo'])                               # equipo no listado: sin ajuste
    assert r.loc['a', 'liga_club'] == 'Ecuador Serie A'


def test_liga_sin_factor_nunca_vale_1():
    r = contexto.ajustar(PERF, 'sics', EQ, cfg=CFG).set_index('jugador')
    assert pd.isna(r.loc['c', 'puntos_ajustados'])                            # factor pendiente
    assert pd.isna(r.loc['d', 'puntos_ajustados'])                            # sin alias
    fuera = contexto.ligas_sin_factor(PERF, 'sics', cfg=CFG)
    assert any('factor pendiente' in f for f in fuera) and any('sin alias' in f for f in fuera)


def test_no_se_recorta_a_100():
    p = pd.DataFrame({'jugador': ['a'], 'puntos': [95.0], 'liga': ['LIGAPRO SERIE A']})
    r = contexto.ajustar(p, 'sics', pd.Series({'a': 'UNIVERSIDAD CATOLICA'}), cfg=CFG)
    assert r.puntos_ajustados.item() > 100


def test_otro_proveedor_usa_sus_alias():
    r = contexto.ajustar(PERF, 'wyscout', cfg=CFG)
    assert r.puntos_ajustados.isna().all()                                    # no hay alias de Wyscout aquí


def test_config_real_bien_formada():
    c = contexto.config()
    assert c['ligas'][c['referencia']]['factor'] == 1.0
    for v in c['ligas'].values():
        assert set(v['alias']) <= {'sics', 'wyscout'}
