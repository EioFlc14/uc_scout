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


def test_un_solo_factor_por_liga_para_todos_los_puestos():
    """El mismo score en la misma liga da el mismo ajustado, sea cual sea el puesto."""
    p = pd.DataFrame({'jugador': ['a', 'b', 'c'], 'puntos': [70.0] * 3,
                      'liga': ['LIGAPRO SERIE B'] * 3,
                      'puesto': ['Central', 'Extremo', 'Arquero']})
    r = contexto.ajustar(p, 'sics', cfg=CFG)
    assert r.factor_liga.eq(0.8).all()
    assert r.puntos_ajustados.eq(70 * 0.8).all()


@pytest.mark.parametrize('factor', [{'Central': 0.9, 'Extremo': 0.8}, [0.9, 0.8], '0.8', 0, -1, True])
def test_rechaza_factores_que_no_son_un_numero_positivo(factor):
    cfg = {**CFG, 'ligas': {**CFG['ligas'], 'Ecuador Serie B': {'factor': factor, 'alias': {}}}}
    with pytest.raises(ValueError, match='Ecuador Serie B'):
        contexto.ajustar(PERF, 'sics', cfg=cfg)


def test_referencia_vale_1():
    cfg = {**CFG, 'ligas': {**CFG['ligas'], 'Ecuador Serie A': {'factor': 1.2, 'alias': {}}}}
    with pytest.raises(ValueError, match='referencia'):
        contexto.validar(cfg)


def test_ranking_entre_ligas_de_punta_a_punta(monkeypatch):
    """Cada uno se puntúa en su liga, se lleva a la escala de la referencia y todos
    van a una sola lista ordenada por el ajustado. Una liga sin peso queda fuera."""
    from uc_scout.app import datos as D
    cfg = {'referencia': 'Ecuador Serie A',
           'ligas': {'Ecuador Serie A': {'factor': 1.0, 'alias': {'sics': ['LIGAPRO SERIE A']}},
                     'Uruguay Primera': {'factor': 1.10, 'alias': {'sics': ['URUGUAY PRIMERA']}},
                     'Panama LPF': {'factor': 0.85, 'alias': {'sics': ['PANAMA LPF']}},
                     'Venezuela Primera': {'factor': None, 'alias': {'sics': ['VENEZUELA PRIMERA']}}},
           'equipos': {}}
    monkeypatch.setattr(contexto, 'config', lambda: cfg)
    filas = [('ecu', 'LIGAPRO SERIE A', 80.0), ('pan', 'PANAMA LPF', 90.0),
             ('uru', 'URUGUAY PRIMERA', 78.0), ('ven', 'VENEZUELA PRIMERA', 99.0)]
    per = pd.DataFrame([{'jugador': j, 'liga': l, 'temporada': '2026', 'puesto': 'Central',
                         'perfil': 'central_area', 'puntos': p, 'cobertura': 1.0} for j, l, p in filas])
    tem = per[['jugador', 'liga', 'temporada']].assign(minutos=1800, partidos=20)
    jug = pd.DataFrame({'jugador_id': [j for j, _, _ in filas], 'nombre': [j.upper() for j, _, _ in filas]})
    d = D.Datos('sics', pd.DataFrame(), pd.DataFrame(), per, jug, tem)

    r, fuera = D.ranking_entre_ligas(d, '2026', 'Central', 'central_area')
    assert list(r.jugador) == ['uru', 'ecu', 'pan']                 # el 90 de Panamá queda tercero
    assert list(r.posicion) == [1, 2, 3]
    assert r.puntos_ajustados.tolist() == pytest.approx([78 * 1.10, 80.0, 90 * 0.85])
    assert 'ven' not in set(r.jugador)                              # sin peso: fuera, nunca 1
    assert any('Venezuela' in f for f in fuera)
    assert contexto.lectura_ajustado(cfg) == 'Qué nivel tendría este jugador si jugara en Ecuador Serie A'
