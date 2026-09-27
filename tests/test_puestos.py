"""config/puestos.yaml contra los datos: las marcas `visto` tienen que ser exactas
y ningún código de las muestras puede quedar sin puesto."""
import pytest

from uc_scout import puestos
from uc_scout.ingest import obtener
from uc_scout.ingest.sics_csv import parsear as p_csv
from uc_scout.ingest.wyscout_xlsx import parsear as p_wy
from uc_scout.rutas import DATA


@pytest.fixture(scope='module')
def wy():
    return p_wy(obtener('wyscout', str(DATA / 'Player stats A. Londoño - Wyscout.xlsx')))


@pytest.fixture(scope='module')
def csv():
    return p_csv(obtener('sics_csv', str(DATA / 'SICS.tv-players J24.csv')))


def test_visto_wyscout_es_exacto(wy):
    en_datos = {c.strip() for v in wy.posicion.dropna() for c in v.split(',')}
    t = puestos.tabla()['wyscout']['codigos']
    assert en_datos <= set(t), sorted(en_datos - set(t))
    assert {c for c, v in t.items() if v['visto']} == en_datos


def test_visto_sics_es_exacto(csv):
    t = puestos.tabla()['sics_csv']['codigos']
    assert {c for c, v in t.items() if v['visto']} == set(csv.posicion.dropna())


def test_csv_todos_con_puesto(csv):
    p = puestos.puesto_sics_csv(csv)
    assert p.notna().all()
    assert p[csv.jugador == 'LARA JOHAN'].item() == 'Arquero'
    assert p[csv.jugador == 'LONDONO AZARIAS'].item() == 'Extremo'


def test_minutos_y_puesto_temporada_wyscout(wy):
    m = puestos.minutos_por_puesto_wyscout(wy, ['jugador_wyscout', 'competicion'])
    # el reparto conserva los minutos de las filas con puesto
    con = wy[wy.posicion.notna()]
    assert m.dropna(subset=['puesto']).minutos.sum() == pytest.approx(con.minutos.sum())
    assert m.codigo_desconocido.isna().all()
    # las 4 filas con posición 0 quedan sin puesto, no se adivinan
    assert m.puesto.isna().sum() == 4
    pt = puestos.puesto_temporada(m, ['jugador_wyscout', 'competicion'])
    assert pt.cuota.between(0, 1).all()
    assert pt.puesto.isin(puestos.tabla()['puestos']).all()
