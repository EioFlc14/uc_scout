"""Aceptación del parser del JSON de SICS sobre la muestra de data/ (Libertad-UC, J24).

Las cifras esperadas son las que CLAUDE.md da por verificadas (§4.1, §4.2). Si un
test falla, o el parser está mal o el documento lo está: no se ajusta el número
sin averiguar cuál de los dos.
"""
import pandas as pd
import pytest

from uc_scout.ingest import obtener
from uc_scout.ingest.sics_json import parsear
from uc_scout.rutas import DATA

JSON = DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json'
CSV = DATA / 'SICS.tv-players J24.csv'


@pytest.fixture(scope='module')
def p():
    return parsear(obtener('sics', str(JSON)))


@pytest.fixture(scope='module')
def ev(p):
    return p.eventos


def test_volumen_y_vocabulario(ev):
    # §4.1: 3.081 eventos, 46 tipos, 85 tags distintos
    assert len(ev) == 3081
    assert ev.evento.nunique() == 46
    assert ev.tags.explode().dropna().nunique() == 85
    assert not ev.evento.str.contains('\n').any()


def test_eventos_sin_jugador(ev):
    # §4.1: 567 sin playerFrom; Pressure 31 de 31; Ball Recovery 47 de 135
    sin = ev[ev.jugador_id.isna()]
    assert len(sin) == 567
    assert (ev.evento == 'Pressure').sum() == 31
    assert sin.evento.eq('Pressure').sum() == 31
    assert sin.evento.eq('Ball Recovery').sum() == 47
    assert ev.evento.eq('Ball Recovery').sum() == 135


def test_jugadores_con_eventos(ev):
    # §4.1: 31 jugadores con eventos, ambos equipos
    assert ev.jugador_id.dropna().nunique() == 31


def test_coordenadas_norm(p, ev):
    # 1.517 con norm = raw y 1.354 con norm = espejo (105-x, 68-y); total 2.871.
    # CLAUDE.md decía 1.520 / 1.351 hasta el 2026-09-27: no se pudo reproducir con
    # ningún método, y 1.517 es exactamente el número de eventos cuyo equipo ataca
    # de izquierda a derecha según attackingDirection (ver el test siguiente).
    c = ev.dropna(subset=['x_ini'])
    igual = (c.x_ini - c.x_ini_raw).abs().lt(0.011) & (c.y_ini - c.y_ini_raw).abs().lt(0.011)
    espejo = (c.x_ini - (105 - c.x_ini_raw)).abs().lt(0.011) & (c.y_ini - (68 - c.y_ini_raw)).abs().lt(0.011)
    assert igual.sum() == 1517
    assert espejo.sum() == 1354
    assert (c.x_ini.between(0, 105) & c.y_ini.between(0, 68)).all()


def test_norm_es_relativa_al_equipo_del_evento(ev):
    # attackingDirection: Libertad ataca de izq. a der. en el 1t, la UC en el 2t.
    # Espejo exactamente cuando el equipo del evento NO ataca de izq. a der.
    izq_der = {1: 4996, 2: 4989}
    c = ev.dropna(subset=['x_ini'])
    esperado_espejo = c.equipo_id != c.periodo.map(izq_der)
    real_espejo = (c.x_ini - (105 - c.x_ini_raw)).abs().lt(0.011)
    assert (esperado_espejo == real_espejo).all()


def test_tiempo_continuo(ev):
    assert ev[ev.periodo == 2].t_ini_s.min() >= ev[ev.periodo == 1].t_fin_s.max()


def test_espejos(ev):
    # Los "Against" van con el equipo que defiende y NO duplican la acción propia
    esp = ev[ev.es_espejo]
    assert set(esp.evento) == {'Assist Against', 'Killer Pass Against', 'One-Two Against',
                               'Set Pieces Against', 'Shot Against', 'Side Balls Against'}
    for propio in ('Shot', 'Killer Pass', 'Set Pieces'):
        a = ev[ev.evento == propio].set_index('id_grupo').equipo_id
        b = ev[ev.evento == f'{propio} Against'].set_index('id_grupo').equipo_id
        assert (a.sort_index() != b.sort_index()).all()


def test_reproduce_csv_sics(ev):
    """§4.2: el JSON reproduce exactamente el CSV — 12 jugadores × 5 métricas,
    más Ball Recoveries (§4.1)."""
    csv = pd.read_csv(CSV)
    propio = ev[~ev.es_espejo & ev.jugador.notna()]
    g = propio.groupby('jugador')
    calc = pd.DataFrame({
        'Passes': g.apply(lambda d: (d.evento == 'Pass').sum()),
        'Accurate Passes': g.apply(lambda d: ((d.evento == 'Pass') & d.tags.map(lambda t: 'Accurate' in t)).sum()),
        'Shots': g.apply(lambda d: (d.evento == 'Shot').sum()),
        'Dribbling': g.apply(lambda d: (d.evento == 'Dribbling').sum()),
        'Killer Passes': g.apply(lambda d: (d.evento == 'Killer Pass').sum()),
        'Ball Recoveries': g.apply(lambda d: (d.evento == 'Ball Recovery').sum()),
    })
    assert set(csv.Players) <= set(calc.index), set(csv.Players) - set(calc.index)
    real = csv.set_index('Players')[calc.columns].fillna(0).astype(int)
    diff = (calc.loc[real.index] - real)
    assert (diff == 0).all().all(), diff[(diff != 0).any(axis=1)]


def test_alineaciones(p):
    a = p.alineaciones
    assert a.jugador_id.is_unique
    assert set(a.estado) <= {'start', 'sub'}
    assert (a.groupby('equipo_id').estado.apply(lambda s: (s == 'start').sum()) == 11).all()
