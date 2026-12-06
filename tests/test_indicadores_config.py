"""config/indicadores_<proveedor>.yaml contra config/mapeo_<proveedor>.yaml (§4.11, §5.21).

  · un indicador solo usa métricas que el mapeo asigna a ESE criterio, o, en SICS,
    métricas del JSON de partido (`solo_json`) en criterios cuyo mapeo pide el JSON;
  · toda métrica del mapeo se usa o se justifica en `no_usadas`;
  · las columnas existen de verdad en el export (las `solo_json`, no: no llegaron;
    en Wyscout, el export de liga las trae o las declara no disponibles).
"""
from pathlib import Path

import pytest
import yaml

from uc_scout.ingest import obtener
from uc_scout.ingest.sics_csv import parsear_temporada
from uc_scout.ingest.wyscout_liga import config as cfg_wy_liga
from uc_scout.rutas import CONFIG

FIX = Path(__file__).parent / 'fixtures'

BLOQUE_1 = set('GK_005 CB_004 CB_008 CB_009 FB_005 FB_006 FB_012 FB_013 DM_003 DM_004 DM_005 '
               'DM_007 TH_004 TH_007 TH_008 WG_013 WG_006 WG_011 ST_002 ST_006 ST_008'.split())
CAMPO = {'sics': 'csv', 'wyscout': 'wy'}
TIPOS = {'por90', 'proporcion', 'diferencia_por90', 'cociente'}


def carga(nombre):
    with open(CONFIG / nombre, encoding='utf-8') as f:
        return yaml.safe_load(f)


SOLO_JSON = set(carga('indicadores_sics.yaml')['solo_json'])


def columnas(ind):
    return {ind[k] for k in ('num', 'den', 'resta') if k in ind}


@pytest.fixture(scope='module')
def export():
    return {
        'sics': set(parsear_temporada(obtener('sics_csv', str(
            FIX / 'sics_temporada' / 'sics_temporada_LIGAPRO-SERIE-A_2026_muestra.csv'))).columns),
        # export de liga: las columnas que se reconstruyen y las que declara no disponibles
        'wyscout': set(cfg_wy_liga()['columnas']) | set(cfg_wy_liga()['no_disponibles']),
    }


@pytest.mark.parametrize('prov', ['sics', 'wyscout'])
def test_contra_el_mapeo(prov, export):
    ind = carga(f'indicadores_{prov}.yaml')
    mapeo = carga(f'mapeo_{prov}.yaml')['criterios']
    assert set(ind['criterios']) >= BLOQUE_1
    for cid, c in ind['criterios'].items():
        del_mapeo = set(mapeo[cid].get(CAMPO[prov]) or [])
        usadas = set().union(*(columnas(i) for i in c['indicadores']))
        deriv = SOLO_JSON if prov == 'sics' else set()
        if usadas & deriv:
            assert mapeo[cid].get('json'), f'{cid}: usa métricas del JSON sin que su mapeo lo pida'
        usadas -= deriv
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


def test_sics_solo_json_son_los_15_criterios_sin_dato():
    """Las métricas del JSON solo aparecen en los 15 criterios de zona y secuencia
    (§7.2 punto 14), que hoy quedan sin dato en SICS."""
    ind = carga('indicadores_sics.yaml')
    con_json = {cid for cid, c in ind['criterios'].items()
                if set().union(*(columnas(i) for i in c['indicadores'])) & SOLO_JSON}
    assert len(SOLO_JSON) == 28
    assert con_json == set('CB_001 CB_005 FB_001 FB_004 FB_007 FB_009 FB_014 DM_002 DM_008 SH_004 '
                           'SH_010 TH_001 WG_003 WG_007 ST_005'.split())
