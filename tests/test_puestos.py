"""config/puestos.yaml contra los datos: ningún código de las muestras puede quedar
sin puesto, y lo que aparece en ellas tiene que estar marcado `visto`. En SICS la
marca es exacta contra la muestra + los CSV de temporada de data/raw; en Wyscout,
las descargas de data/raw traen más códigos que la muestra y no se releen aquí."""
import pandas as pd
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
    assert en_datos <= {c for c, v in t.items() if v['visto']}


def test_visto_sics_es_exacto(csv):
    from uc_scout.ingest.sics_csv import parsear_temporada
    from uc_scout.rutas import RAW
    vistos = set(csv.posicion.dropna())
    for f in sorted((RAW / 'sics').glob('sics_temporada_*.csv')):
        vistos |= set(parsear_temporada(obtener('sics_csv', str(f))).posicion.dropna())
    t = puestos.tabla()['sics_csv']['codigos']
    assert {c for c, v in t.items() if v['visto']} == vistos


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


# --- puesto desde el sistema y la casilla del JSON (config/formaciones_sics.yaml)

def _muestra_json():
    from uc_scout.ingest.sics_json import parsear as p_json
    return p_json(obtener('sics', str(DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json')))


def test_formaciones_bien_formadas():
    f = puestos.formaciones()
    assert {'4-3-3', '4-2-3-1', '5-4-1'} <= set(f['formaciones'])
    assert set(f['compatibles']) == set(puestos.tabla()['puestos'])


def test_casilla_coincide_con_el_csv():
    """Titulares por casilla y suplentes por herencia: los 12 que trae el CSV."""
    from uc_scout.ingest.sics_csv import parsear as p_csv
    p = _muestra_json()
    r = puestos.puesto_sics_json(p.alineaciones, p.eventos)
    a = p.alineaciones.set_index('jugador_id')
    r['nombre'] = r.jugador_id.map(a.apellido + ' ' + a.nombre)
    c = p_csv(obtener('sics_csv', str(DATA / 'SICS.tv-players J24.csv')))
    csv = pd.Series(puestos.puesto_sics_csv(c).values, index=c.jugador.values)
    x = r[r.nombre.isin(csv.index)]
    assert len(x) == 12
    assert (x.puesto.values == csv[x.nombre].values).all()
    assert set(x[x.origen_puesto.str.startswith('heredado')].nombre) == {'CLAVIJO EMILIANO', 'LONDONO AZARIAS'}


def test_todos_con_puesto_y_dudosos_marcados():
    p = _muestra_json()
    r = puestos.puesto_sics_json(p.alineaciones, p.eventos)
    a = p.alineaciones.set_index('jugador_id')
    assert r.puesto.notna().all() and len(r) == 31
    dud = set(r[r.origen_puesto.str.endswith('_dudoso')].jugador_id.map(a.apellido))
    assert {'PATTA', 'RODRIGUEZ'} <= dud                   # "Forward" de carrileros en el 5-4-1


def test_sistema_desconocido_no_se_adivina():
    p = _muestra_json()
    al = p.alineaciones.assign(modulo='2-3-5')
    r = puestos.puesto_sics_json(al, p.eventos)
    assert r.puesto.isna().all() and r.origen_puesto.isna().all()
