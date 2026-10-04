"""Métricas derivadas del JSON (config/derivadas_sics.yaml). No hay columna del CSV
contra la que verificarlas: se prueban las convenciones del dato en que se
apoyan y la coherencia interna (subconjuntos, cobertura de los dos equipos)."""
import pandas as pd
import pytest

from uc_scout.ingest import obtener
from uc_scout.ingest.sics_json import parsear
from uc_scout.metrics import derivadas
from uc_scout.metrics.recetas import aplicar
from uc_scout.metrics.tabla_sics import recetas
from uc_scout.rutas import DATA


@pytest.fixture(scope='module')
def partido():
    return parsear(obtener('sics', str(DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json')))


@pytest.fixture(scope='module')
def d(partido):
    return derivadas.calcular(partido.eventos)


def test_clip_centrado_alinea_las_anotaciones_del_pase(partido):
    """Killer Pass / Side Balls / Assist anotan un Pass: con el instante corregido
    caen en el mismo segundo que él; con t_ini a secas, casi nunca."""
    ev = partido.eventos.assign(t=derivadas.instante(partido.eventos))
    pases = ev[ev.evento == 'Pass']
    for tipo in ('Killer Pass', 'Side Balls', 'Assist'):
        a = ev[(ev.evento == tipo) & ~ev.es_espejo]
        cerca = [((pases.jugador_id == r.jugador_id) & ((pases.t - r.t).abs() <= 1)).any()
                 for r in a.itertuples()]
        crudo = [((pases.jugador_id == r.jugador_id) & (pases.t_ini_s == r.t_ini_s)).any()
                 for r in a.itertuples()]
        assert sum(cerca) / len(a) >= 0.9, tipo
        assert sum(crudo) / len(a) < 0.1, tipo


def test_sincronizada_con_la_config(d):
    assert list(d.columns) == derivadas.nombres()
    assert (d >= 0).all().all()


def test_los_dos_equipos(partido, d):
    con_eventos = set(partido.eventos.jugador_id.dropna())
    assert con_eventos <= set(d.index)
    assert len(con_eventos) == 31                                # §4.1


@pytest.mark.parametrize('parte,todo', [
    ('Defensive Duels Won in Own Box', 'Defensive Duels in Own Box'),
    ('Defensive Duels in Own Box', 'Defensive Actions in Own Box'),
    ('Defensive Duels Won Out of Position', 'Defensive Duels Out of Position'),
    ('Defensive Duels Won after Opponent Cross', 'Defensive Duels after Opponent Cross'),
    ('Defensive Duels after Opponent Cross', 'Defensive Actions after Opponent Cross'),
    ('Accurate Passes under Pressure', 'Passes under Pressure'),
    ('Receptions between Lines then Forward', 'Receptions between Lines'),
    ('Accurate Passes from Inside Lane', 'Passes from Inside Lane'),
    ('Productive Actions in Opposite Box', 'Actions in Opposite Box'),
    ('Losses in Opposite Box', 'Actions in Opposite Box'),
])
def test_subconjuntos(d, parte, todo):
    assert (d[parte] <= d[todo]).all()


def test_contra_las_recetas_verificadas(partido, d):
    """Lo que filtra una zona o una ventana nunca supera al total verificado."""
    r = recetas()['recetas']
    tot = aplicar(partido.eventos, {k: r[k] for k in
                                    ('Passes', 'Passes Received', 'Defensive Duels', 'Ball Recoveries')},
                  clave='id').reindex(d.index).fillna(0)
    assert (d['Passes under Pressure'] <= tot['Passes']).all()
    assert (d['Progressive Passes'] <= tot['Passes']).all()
    assert (d['Receptions between Lines'] <= tot['Passes Received']).all()
    assert (d['Receptions followed by Pass'] <= tot['Passes Received']).all()
    # área propia y "fuera de la posición" son zonas disjuntas
    assert (d['Defensive Duels in Own Box'] + d['Defensive Duels Out of Position']
            <= tot['Defensive Duels']).all()
    assert (d['Recoveries after Team Loss'] <= tot['Ball Recoveries']).all()


def test_el_arquero_defiende_su_area_y_no_la_rival(partido, d):
    al = partido.alineaciones
    lara = al[al.apellido == 'LARA'].jugador_id.item()
    assert d.loc[lara, 'Defensive Actions in Own Box'] > 0
    assert d.loc[lara, 'Actions in Opposite Box'] == 0


def test_tempo_plausible(d):
    con = d[d['Receptions followed by Pass'] > 0]
    media = con['Retention Seconds'].sum() / con['Receptions followed by Pass'].sum()
    assert 1 <= media <= 6
    assert (con['Retention Seconds'] <= con['Receptions followed by Pass']
            * derivadas.config()['parametros']['retencion_max_s']).all()


def test_totales_de_la_muestra(d):
    """Totales del partido de muestra con los parámetros de 2026-10-04. La versión
    vectorizada reprodujo celda por celda la de bucles; esto fija el resultado
    para que una optimización futura no lo cambie sin que se note. Si se cambia
    un parámetro de config/derivadas_sics.yaml, actualizar aquí a propósito."""
    assert {k: int(v) for k, v in d.sum().items()} == {
        'Defensive Actions in Own Box': 52, 'Defensive Duels in Own Box': 16,
        'Defensive Duels Won in Own Box': 10, 'Defensive Duels Out of Position': 72,
        'Defensive Duels Won Out of Position': 42, 'Interceptions Out of Position': 26,
        'Defensive Actions after Opponent Cross': 26, 'Defensive Duels after Opponent Cross': 8,
        'Defensive Duels Won after Opponent Cross': 6, 'Defensive Actions after Opponent One-Two': 2,
        'Passes under Pressure': 308, 'Accurate Passes under Pressure': 284,
        'Second Ball Recoveries': 2, 'Duels after Team Loss': 6, 'Recoveries after Team Loss': 7,
        'Retention Seconds': 1806, 'Receptions followed by Pass': 599, 'Progressive Passes': 220,
        'Receptions between Lines': 219, 'Receptions between Lines then Forward': 56,
        'Passes from Inside Lane': 262, 'Accurate Passes from Inside Lane': 222,
        'Receptions in Inside Lane': 246, 'Box Receptions from Far Side': 15,
        'Same Lane Connections': 258, 'Actions in Opposite Box': 47,
        'Productive Actions in Opposite Box': 16, 'Losses in Opposite Box': 20}
