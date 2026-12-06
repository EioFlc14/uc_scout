"""config/puestos.yaml contra los datos: ningún código de las muestras puede quedar
sin puesto, y lo que aparece en ellas tiene que estar marcado `visto`. En SICS se
comprueba contra la muestra y los CSV de temporada de data/raw (todo lo que aparece
está marcado; hay marcados de ligas y archivos que ya no se guardan); en Wyscout,
las descargas de data/raw traen más códigos que la muestra y no se releen aquí."""
from pathlib import Path

import pytest

from uc_scout import puestos
from uc_scout.ingest import obtener
from uc_scout.ingest.sics_csv import parsear_temporada
from uc_scout.ingest.wyscout_liga import parsear as p_wy_liga


@pytest.fixture(scope='module')
def wy():
    f = Path(__file__).parent / 'fixtures' / 'wyscout_liga' / 'wyscout_liga_ECUADOR-SERIE-A_2026_2026-05-23.xlsx'
    return p_wy_liga(obtener('wyscout_liga', str(f)))


@pytest.fixture(scope='module')
def csv():
    f = Path(__file__).parent / 'fixtures' / 'sics_temporada' / 'sics_temporada_LIGAPRO-SERIE-A_2026_muestra.csv'
    d = parsear_temporada(obtener('sics_csv', str(f)))
    return d[~d.sin_minutos]


def test_visto_wyscout_es_exacto(wy):
    en_datos = {c.strip() for v in wy.posicion.dropna() for c in v.split(',')}
    t = puestos.tabla()['wyscout']['codigos']
    assert en_datos <= set(t), sorted(en_datos - set(t))
    assert en_datos <= {c for c, v in t.items() if v['visto']}


def test_visto_sics(csv):
    from uc_scout.rutas import RAW
    vistos = set(csv.posicion.dropna())
    for f in sorted((RAW / 'sics').glob('sics_temporada_*.csv')):
        vistos |= set(parsear_temporada(obtener('sics_csv', str(f))).posicion.dropna())
    t = puestos.tabla()['sics_csv']['codigos']
    assert vistos <= {c for c, v in t.items() if v['visto']}, sorted(vistos - set(t))


def test_csv_todos_con_puesto(csv):
    p = puestos.puesto_sics_csv(csv)
    assert p.notna().all()
    assert (p[csv.macro == 'Goalkeeper'] == 'Arquero').all()   # arqueros: sin posición detallada


def test_minutos_y_puesto_temporada_wyscout(wy):
    m = puestos.minutos_por_puesto_wyscout(wy, ['jugador_id', 'liga'])
    # el reparto conserva los minutos de las filas con puesto
    con = wy[wy.posicion.notna()]
    assert m.dropna(subset=['puesto']).minutos.sum() == pytest.approx(con.minutos.sum())
    assert m.codigo_desconocido.isna().all()
    pt = puestos.puesto_temporada(m, ['jugador_id', 'liga'])
    assert pt.cuota.between(0, 1).all()
    assert pt.puesto.isin(puestos.tabla()['puestos']).all()
