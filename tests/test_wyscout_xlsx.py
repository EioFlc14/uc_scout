"""Aceptación del parser de Wyscout sobre la muestra (A. Londoño, carrera completa).

Cifras esperadas: CLAUDE.md §4.4 (estructura) y §4.3 (valores de Libertad-UC).
"""
import pytest
import yaml

from uc_scout.ingest import obtener
from uc_scout.ingest.wyscout_xlsx import IDENTIFICACION, parsear
from uc_scout.rutas import CONFIG, DATA

XLSX = DATA / 'Player stats A. Londoño - Wyscout.xlsx'


@pytest.fixture(scope='module')
def df():
    return parsear(obtener('wyscout', str(XLSX)))


def test_estructura(df):
    # §4.4: 188 filas, 72 columnas, carrera 2020-11 → 2026-08, 13 competiciones
    assert len(df) == 188
    metricas = [c for c in df.columns if c not in
                {'jugador_id', 'jugador_wyscout', 'archivo', 'carpeta', 'local', 'visitante', 'goles_local',
                 'goles_visitante', 'sufijo_marcador', *IDENTIFICACION.values()}]
    assert len(metricas) + len(IDENTIFICACION) == 72
    assert df.fecha.min().strftime('%Y-%m') == '2020-11'
    assert df.fecha.max().strftime('%Y-%m') == '2026-08'
    assert df.competicion.nunique() == 13
    assert df.posicion.isna().sum() == 4          # §4.4: 4 filas con posición 0
    assert (df.jugador_wyscout == 'A. Londoño').all()
    assert df.sufijo_marcador.value_counts().to_dict() == {'P': 2, 'E': 1}


def test_todas_las_metricas_del_mapeo_existen(df):
    with open(CONFIG / 'mapeo_wyscout.yaml', encoding='utf-8') as f:
        mapeo = yaml.safe_load(f)['criterios']
    citadas = {m for c in mapeo.values() for m in (c.get('wy') or [])}
    assert citadas, 'el mapeo no cita métricas'
    assert citadas <= set(df.columns), sorted(citadas - set(df.columns))


def test_valores_libertad_uc(df):
    # §4.3, columna Wyscout
    r = df[(df.local == 'Libertad') & (df.fecha == '2026-08-10')].iloc[0]
    assert (r.goles_local, r.goles_visitante) == (2, 1)
    esperado = {'minutos': 55, 'Tiros': 2, 'Tiros a puerta': 1, 'Pases': 20,
                'Pases logrados': 18, 'Pases recibidos': 15, 'Regates': 4,
                'Regates logrados': 3, 'Duelos': 11, 'Duelos ganados': 5, 'Centros': 2,
                'Centros precisos': 2, 'xG': 0.10, 'xA': 0.12,
                'Toques en el área de penalti': 2}
    for k, v in esperado.items():
        assert r[k] == pytest.approx(v), k


def test_homonimo_numerado_y_archivo_sin_nombre():
    """El navegador numera los homónimos de un plantel ("A. Mina (1)"): el número va
    al id, no al nombre. "Player stats undefined" no dice de quién es: se rechaza."""
    from uc_scout.ingest.wyscout_xlsx import _ARCHIVO
    m = _ARCHIVO.match('Player stats A. Mina (1).xlsx')
    assert (m['jugador'], m['copia']) == ('A. Mina', ' (1)')
    assert _ARCHIVO.match('Player stats A. Londoño - Wyscout.xlsx')['copia'] is None
    with pytest.raises(ValueError, match='undefined'):
        parsear({'archivo': 'Player stats undefined.xlsx', 'filas': [[]]})
