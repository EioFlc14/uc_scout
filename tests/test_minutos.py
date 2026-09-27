"""Minutos jugados contra el `Play Time` del CSV de SICS (Libertad-UC, J24)."""
import pandas as pd
import pytest

from uc_scout.ingest import obtener
from uc_scout.ingest.sics_json import parsear
from uc_scout.metrics.minutos import minutos_jugados
from uc_scout.rutas import DATA


@pytest.fixture(scope='module')
def m():
    p = parsear(obtener('sics', str(DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json')))
    return minutos_jugados(p.eventos, p.alineaciones)


def test_reproduce_play_time_del_csv(m):
    # Los 12 jugadores del CSV: redondeado al minuto, coincide exacto
    csv = pd.read_csv(DATA / 'SICS.tv-players J24.csv').set_index('Players')['Play Time']
    calc = m.assign(jug=m.apellido + ' ' + m.nombre).set_index('jug').minutos
    diff = calc.loc[csv.index].round().astype(int) - csv.astype(int)
    assert (diff == 0).all(), diff[diff != 0]


def test_roja_corta_los_minutos(m):
    # Libertad: ESTACIO entra en el cambio de 4329 s y es expulsado a 5746 s
    r = m[m.motivo_salida == 'roja']
    assert set(r.apellido) == {'ESTACIO', 'CORTEZ'}
    est = r[r.apellido == 'ESTACIO'].iloc[0]
    assert (est.t_entra_s, est.t_sale_s) == (4329, 5746)


def test_coherencia(m):
    assert (m.minutos >= 0).all()
    assert m.minutos.max() == pytest.approx(6369 / 60)
    # 11 titulares por equipo con minutos > 0; suplentes que no entran, 0
    assert (m[m.estado == 'start'].minutos > 0).all()
    # cada cambio es una salida y una entrada del mismo equipo en el mismo segundo
    assert (m.motivo_salida == 'cambio').sum() == 9
    assert ((m.estado == 'sub') & (m.minutos > 0)).sum() == 9
