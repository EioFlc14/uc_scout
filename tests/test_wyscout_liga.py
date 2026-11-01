"""Export de liga entera de Wyscout (§7.2 punto 23) y su paso por el pipeline.

Fixture: 9 filas reales del export de Serie A 2026 con corte al 2026-05-23, con
A. Londoño, los dos "A. Mina" de Emelec y seis jugadores más de la Cato.
"""
import shutil

import numpy as np
import pandas as pd
import pytest

from uc_scout import pipeline
from uc_scout.ingest import obtener
from uc_scout.ingest.wyscout_liga import config, meta, parsear
from uc_scout.rutas import DATA
from uc_scout.scoring.motor import _yaml, columnas_usadas

FIX = DATA.parent / 'tests' / 'fixtures' / 'wyscout_liga' / 'wyscout_liga_ECUADOR-SERIE-A_2026_2026-05-23.xlsx'
LONDONO = DATA / 'Player stats A. Londoño - Wyscout.xlsx'


@pytest.fixture(scope='module')
def wl():
    return parsear(obtener('wyscout_liga', str(FIX)))


def test_meta_desde_el_nombre():
    assert meta(FIX.name) == {'liga': 'Ecuador. Liga Pro', 'temporada': '2026', 'corte': '2026-05-23'}
    with pytest.raises(ValueError):
        meta('Ecuador Serie A 2026.xlsx')
    with pytest.raises(ValueError):
        meta('wyscout_liga_MARTE-SERIE-A_2026_x.xlsx')


def test_toda_columna_de_los_indicadores_tiene_regla():
    """Traducida desde el export de liga o declarada como no disponible: nada se
    queda fuera sin decirlo."""
    cfg = config()
    usadas = columnas_usadas(_yaml('indicadores_wyscout.yaml'))
    assert usadas <= set(cfg['columnas']) | set(cfg['no_disponibles'])
    assert not set(cfg['columnas']) & set(cfg['no_disponibles'])


def test_reconstruye_totales(wl):
    assert len(wl) == 9
    lo = wl[wl.jugador_wyscout == 'A. Londoño'].iloc[0]
    assert lo.jugador_id == 'liga:Universidad Católica/A. Londoño'
    assert lo.minutos == 523
    # por90 × minutos / 90 y % × base; los logrados nunca superan al total
    assert lo.Pases == pytest.approx(154, abs=0.5)
    assert (wl['Pases logrados'] <= wl.Pases + 1e-9).all()
    assert (wl['Duelos ganados'] <= wl.Duelos + 1e-9).all()
    assert wl.Despejes.isna().all()                      # no viene en la plantilla
    # homónimos del mismo equipo: ids distintos
    mina = wl[wl.jugador_wyscout == 'A. Mina'].jugador_id.tolist()
    assert mina == ['liga:Emelec/A. Mina', 'liga:Emelec/A. Mina (2)']


def test_en_el_pipeline_la_liga_entera_manda_en_su_temporada(tmp_path):
    raw = tmp_path / 'raw'
    (raw / 'wyscout_liga').mkdir(parents=True)
    (raw / 'wyscout' / 'UniversidadCatolica').mkdir(parents=True)
    shutil.copy(FIX, raw / 'wyscout_liga' / FIX.name)
    shutil.copy(LONDONO, raw / 'wyscout' / 'UniversidadCatolica' / 'Player stats A. Londoño.xlsx')
    man = pipeline.ejecutar(raw, tmp_path / 'out', umbral=0)
    assert man['proveedores']['wyscout']['export_liga'][FIX.name]['liga'] == 'Ecuador. Liga Pro'
    t = pd.read_parquet(tmp_path / 'out' / 'wyscout_temporada.parquet')
    lp = t[(t.liga == 'Ecuador. Liga Pro') & (t.temporada == '2026')]
    # en Liga Pro 2026 solo están las filas del export de liga…
    assert lp.jugador.str.startswith('liga:').all() and len(lp) == 9
    # …y el resto de la carrera de Londoño sigue saliendo de su export por jugador
    otras = t[t.jugador == 'UniversidadCatolica/A. Londoño']
    assert len(otras) and not ((otras.liga == 'Ecuador. Liga Pro') & (otras.temporada == '2026')).any()
    p = pd.read_parquet(tmp_path / 'out' / 'wyscout_perfiles.parquet')
    assert p[p.jugador.str.startswith('liga:')].puntos.notna().all()
    # los criterios que solo usan columnas ausentes salen sin dato para todo el grupo,
    # y su peso se reparte (§5.18): la cobertura no se resiente por eso
    c = pd.read_parquet(tmp_path / 'out' / 'wyscout_criterios.parquet')
    c = c[c.jugador.str.startswith('liga:')]
    assert (c[c.criterio_id == 'CB_006'].estado != 'medido').all()      # despejes orientados
    assert np.allclose(p[p.jugador.str.startswith('liga:')].cobertura, 1)
    tr = pd.read_parquet(tmp_path / 'out' / 'wyscout_partidos.parquet')
    assert tr[tr.jugador.str.startswith('liga:')].partido.str.contains('export de liga').all()


def _liga(liga, equipos, filas=12, minutos=1000, temporada='2026'):
    """Filas sintéticas de un export de liga: `equipos` = {equipo: nº de filas}."""
    return pd.DataFrame([{'jugador_wyscout': f'{e[:3]}{i}', 'equipo': e, 'liga': liga,
                          'temporada': temporada, 'minutos': float(minutos), 'Pases': float(i)}
                         for e, n in equipos.items() for i in range(n)])


def test_pertenencia_ascendidos_descendidos_y_salidas():
    """Con exports de 12 meses: un equipo es de la liga donde suma ≥ 40 % de los
    minutos del equipo mediano; si no es de ninguna liga cubierta, fuera (2026-10-31)."""
    from uc_scout.ingest.wyscout_liga import combinar
    a = _liga('Ecuador. Liga Pro', {**{f'A{i}': 12 for i in range(8)},
                                    'Bajó': 3,           # 4 fechas de 2025 en A
                                    'LAFC': 1})          # se fue a la MLS
    b = _liga('Ecuador. Liga Pro Serie B', {**{f'B{i}': 12 for i in range(8)},
                                           'Bajó': 12,  # 2026 entero en B
                                           'Subió': 3,  # 2025 en B
                                           'A0 U20': 2})  # filial de A0
    a = pd.concat([a, _liga('Ecuador. Liga Pro', {'Subió': 12})])
    wl, info = combinar([a, b, a.head(5)])               # el 3.º repite filas: se quitan
    assert info['repetidas'] == 5
    la = wl.groupby(['liga', 'equipo']).liga_actual.first()
    assert la['Ecuador. Liga Pro', 'Bajó'] == 'Ecuador. Liga Pro Serie B'
    assert la['Ecuador. Liga Pro Serie B', 'Subió'] == 'Ecuador. Liga Pro'
    assert la['Ecuador. Liga Pro Serie B', 'A0 U20'] == 'Ecuador. Liga Pro'
    assert 'LAFC' not in set(wl.equipo)
    assert info['excluidos_fuera_de_cobertura'] == {'Ecuador. Liga Pro': 1}
    assert not wl.duplicated(['jugador_id', 'liga']).any()
    # el mismo jugador en las dos ligas conserva su id: es la misma persona
    bajo = wl[wl.equipo == 'Bajó']
    assert set(bajo[bajo.liga == 'Ecuador. Liga Pro'].jugador_id) <= set(bajo.jugador_id[bajo.liga != 'Ecuador. Liga Pro'])


def test_ajuste_con_la_liga_actual():
    from uc_scout.scoring import contexto
    cfg = {'referencia': 'A', 'ligas': {
        'A': {'factor': 1.0, 'alias': {'wyscout': ['Ecuador. Liga Pro']}},
        'B': {'factor': 0.7, 'alias': {'wyscout': ['Ecuador. Liga Pro Serie B']}}}}
    p = pd.DataFrame({'jugador': ['bajó', 'quedó'], 'puntos': [80.0, 80.0],
                      'liga': ['Ecuador. Liga Pro'] * 2})
    r = contexto.ajustar(p, 'wyscout', cfg=cfg,
                         ligas_actuales=pd.Series({'bajó': 'Ecuador. Liga Pro Serie B', 'quedó': None}))
    r = r.set_index('jugador')
    assert r.loc['bajó', 'puntos_ajustados'] == pytest.approx(56) and r.loc['bajó', 'liga_club'] == 'B'
    assert r.loc['quedó', 'puntos_ajustados'] == pytest.approx(80)
