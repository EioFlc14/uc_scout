"""config/indicadores_<proveedor>.yaml contra config/mapeo_<proveedor>.yaml (§4.11, §5.21).

  · un indicador solo usa métricas que el mapeo asigna a ESE criterio, o métricas
    derivadas (config/derivadas_sics.yaml) declaradas para ese criterio y que
    implementan un `deriv:` de su mapeo;
  · toda métrica del mapeo se usa o se justifica en `no_usadas`;
  · las columnas existen de verdad en el export.
"""
import pytest
import yaml

from uc_scout.ingest import obtener
from uc_scout.ingest.sics_csv import parsear as p_csv
from uc_scout.ingest.wyscout_xlsx import parsear as p_wy
from uc_scout.rutas import CONFIG, DATA

BLOQUE_1 = set('GK_005 CB_004 CB_008 CB_009 FB_005 FB_006 FB_012 FB_013 DM_003 DM_004 DM_005 '
               'DM_007 TH_004 TH_007 TH_008 WG_013 WG_006 WG_011 ST_002 ST_006 ST_008'.split())
CAMPO = {'sics': 'csv', 'wyscout': 'wy'}
TIPOS = {'por90', 'proporcion', 'diferencia_por90', 'cociente'}


def carga(nombre):
    with open(CONFIG / nombre, encoding='utf-8') as f:
        return yaml.safe_load(f)


DERIV = carga('derivadas_sics.yaml')['metricas']


def columnas(ind):
    return {ind[k] for k in ('num', 'den', 'resta') if k in ind}


@pytest.fixture(scope='module')
def export():
    return {
        'sics': set(p_csv(obtener('sics_csv', str(DATA / 'SICS.tv-players J24.csv'))).columns),
        'wyscout': set(p_wy(obtener('wyscout', str(DATA / 'Player stats A. Londoño - Wyscout.xlsx'))).columns),
    }


@pytest.mark.parametrize('prov', ['sics', 'wyscout'])
def test_contra_el_mapeo(prov, export):
    ind = carga(f'indicadores_{prov}.yaml')
    mapeo = carga(f'mapeo_{prov}.yaml')['criterios']
    assert set(ind['criterios']) >= BLOQUE_1
    for cid, c in ind['criterios'].items():
        del_mapeo = set(mapeo[cid].get(CAMPO[prov]) or [])
        usadas = set().union(*(columnas(i) for i in c['indicadores']))
        deriv = DERIV if prov == 'sics' else {}
        for d in usadas & set(deriv):
            assert cid in deriv[d]['criterios'], f'{cid}: derivada {d} no declarada para este criterio'
            assert deriv[d]['implementa'] in (mapeo[cid].get('json') or []), f'{cid}: {d} no implementa su mapeo'
        usadas -= set(deriv)
        assert usadas <= del_mapeo, f'{prov} {cid}: fuera del mapeo {usadas - del_mapeo}'
        sin_uso = del_mapeo - usadas - set(c.get('no_usadas') or {})
        assert not sin_uso, f'{prov} {cid}: métricas del mapeo sin usar ni justificar {sin_uso}'
        assert usadas <= export[prov], f'{prov} {cid}: no existen en el export {usadas - export[prov]}'


@pytest.mark.parametrize('prov', ['sics', 'wyscout'])
def test_forma(prov):
    ind = carga(f'indicadores_{prov}.yaml')
    for cid, c in ind['criterios'].items():
        ids = [i['id'] for i in c['indicadores']]
        assert len(ids) == len(set(ids)), cid
        for i in c['indicadores']:
            assert i['tipo'] in TIPOS, (cid, i)
            assert i.get('sentido', 'mas') in {'mas', 'menos', 'sin_definir'}, (cid, i)
            assert ('den' in i) == (i['tipo'] in ('proporcion', 'cociente')), (cid, i)
            assert ('resta' in i) == (i['tipo'] == 'diferencia_por90'), (cid, i)


def test_sics_cada_columna_tiene_origen():
    rec = carga('recetas_sics_json.yaml')
    ind = carga('indicadores_sics.yaml')
    conocidas = set(rec['recetas']) | set(rec['sin_receta']) | set(ind['metricas_modelo']) | set(DERIV)
    for cid, c in ind['criterios'].items():
        for i in c['indicadores']:
            assert columnas(i) <= conocidas, f'{cid}: sin origen JSON/CSV declarado {columnas(i) - conocidas}'
