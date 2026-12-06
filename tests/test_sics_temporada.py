"""CSV de temporada de SICS (descargas de 2026-10-11) y su paso por el pipeline.

Fixture: 12 filas reales del CSV de Serie A 2026, con jugadores de la Cato y dos
traspasos (fila con minutos + fila vacía).
"""
import shutil

import numpy as np
import pandas as pd
import pytest

from uc_scout import maestra, pipeline
from uc_scout.ingest import obtener
from uc_scout.ingest.sics_csv import es_de_temporada, meta_temporada, parsear_temporada
from uc_scout.rutas import DATA

FIX = DATA.parent / 'tests' / 'fixtures' / 'sics_temporada' / 'sics_temporada_LIGAPRO-SERIE-A_2026_muestra.csv'


@pytest.fixture(scope='module')
def ts():
    return parsear_temporada(obtener('sics_csv', str(FIX)))


def test_meta_desde_el_nombre():
    assert meta_temporada('sics_temporada_LIGA-PROFESIONAL-ARGENTINA_2026-Apertura_completa.csv') == \
        {'liga': 'LIGA PROFESIONAL ARGENTINA', 'temporada': '2026-Apertura'}
    with pytest.raises(ValueError):
        meta_temporada('Ecuador 1 Div 2026.csv')


def test_distingue_temporada_de_partido():
    # el CSV por partido trae el macropuesto en `Team`, no el equipo
    c = obtener('sics_csv', str(FIX))
    i = c['filas'][0].index('Team')
    crudo = {**c, 'filas': [c['filas'][0]] + [f[:i] + ['Forward'] + f[i + 1:] for f in c['filas'][1:]]}
    assert not es_de_temporada(crudo['filas'][0], crudo['filas'][1:])
    with pytest.raises(ValueError, match='por partido'):
        parsear_temporada(crudo)
    assert es_de_temporada(c['filas'][0], c['filas'][1:])


def test_columnas_alineadas_y_traspasos(ts):
    assert len(ts) == 12 and ts.sin_minutos.sum() == 2
    lo = ts.set_index('jugador').loc['LONDONO AZARIAS']
    assert (lo.equipo, lo.macro, lo.posicion, lo.minutos) == ('UNIVERSIDAD CATOLICA', 'Forward', 'Right Winger', 1730)
    assert lo.jugador_id == "LONDONO AZARIAS ('01)"
    # traspaso: las dos filas comparten clave; la vacía no tiene minutos ni datos
    luna = ts[ts.jugador == 'LUNA DANNY'].set_index('equipo')
    assert luna.jugador_id.nunique() == 1
    assert luna.minutos['AUCAS'] == 995 and np.isnan(luna.minutos['DELFIN'])
    assert luna.loc['DELFIN', 'Passes'] == 0
    # con pocas filas, vacío es 0: no se declara ninguna columna sin dato
    assert ts.attrs['columnas_sin_dato'] == [] and ts['Goals Provoked'].notna().all()


def _raw(tmp_path):
    raw = tmp_path / 'raw'
    (raw / 'sics').mkdir(parents=True)
    (raw / 'wyscout').mkdir()
    shutil.copy(FIX, raw / 'sics' / FIX.name)
    return raw


def test_pipeline_con_csv_de_temporada(tmp_path):
    man = pipeline.ejecutar(_raw(tmp_path), tmp_path / 'proc', umbral=0)
    s = man['proveedores']['sics']
    assert s['evaluables'] == 10                        # las 10 filas con minutos
    t = pd.read_parquet(tmp_path / 'proc' / 'sics_temporada.parquet')
    assert t.jugador.str.contains(r"\('\d\d\)$").all()  # clave nombre + año
    c = pd.read_parquet(tmp_path / 'proc' / 'sics_criterios.parquet')
    lo = c[c.jugador == "LONDONO AZARIAS ('01)"].set_index('criterio_id')
    assert lo.estado['WG_003'] == 'sin_dato'            # juego interior: necesitaba el JSON
    assert lo.estado['WG_006'] == 'medido'
    # trazabilidad: una fila por jugador × equipo, la del CSV de temporada
    pp = pd.read_parquet(tmp_path / 'proc' / 'sics_partidos.parquet')
    assert pp[pp.jugador == "LONDONO AZARIAS ('01)"].minutos.sum() == 1730


def test_nombre_completo_de_sics():
    f = maestra.mismo_jugador_completo
    assert f('A. Londoño', 'LONDONO AZARIAS')
    assert f('J. Mina', 'MINA JARA JOSE')
    assert f('J. Wila Peralta', 'JERLY WILA PERALTA JEFFERSON')
    assert f('José Fajardo', "FAJARDO JOSE'")
    assert not f('D. Clavijo', 'CLAVIJO EMILIANO')
    assert not f('A. Londoño', 'LONDONO')
    # dos apellidos en Wyscout, uno en SICS (descargas de 2026-10-25)
    assert f('A. Chére Ayoví', 'CHERE ANTONY')
    assert f('M. Klimowicz Corti', 'KLIMOWICZ MATIAS')
    assert not f('M. Klimowicz Corti', 'KLIMOWICZ LUCA')
    assert not f('A. Chére Ayoví', 'CHERE MORA ANTONY')


def test_maestra_por_temporada_con_traspaso(ts):
    # export de liga de Wyscout: Luna juega hoy en Delfín (en SICS, sus minutos están
    # en Aucas y la fila de Delfín va vacía); Londoño en la Cato
    wy = pd.DataFrame({'jugador_id': ['liga:Delfín/D. Luna', 'liga:Universidad Católica/A. Londoño',
                                      'liga:Barcelona/X. Nadie'],
                       'jugador_wyscout': ['D. Luna', 'A. Londoño', 'X. Nadie'],
                       'equipo': ['Delfín', 'Universidad Católica', 'Barcelona'], 'temporada': '2026'})
    m = maestra.construir_por_temporada(ts, wy, manual={}).set_index('jugador_wyscout')
    assert m.loc['liga:Delfín/D. Luna', 'sics_id'] == "LUNA DANNY ('91)"    # por la fila vacía de Delfín
    assert m.loc['liga:Universidad Católica/A. Londoño', 'sics_id'] == "LONDONO AZARIAS ('01)"
    assert m.loc['liga:Barcelona/X. Nadie', 'metodo'] == 'sin_enlace'


# --- Export en español (descargas de 2026-10-22) -----------------------------

FIX_ES = FIX.parent / 'sics_temporada_URUGUAY-PRIMERA_2026-Apertura_muestra.csv'


def test_export_en_espanol_se_traduce():
    """7 filas reales de Uruguay Apertura: mismas columnas que el export en inglés,
    posiciones traducidas y el centrodelantero sin posición detallada → Delantero."""
    from uc_scout import puestos
    es = parsear_temporada(obtener('sics_csv', str(FIX_ES)))
    en = parsear_temporada(obtener('sics_csv', str(FIX)))
    assert set(es.columns) == set(en.columns)
    assert es.liga.iloc[0] == 'URUGUAY PRIMERA' and es.temporada.iloc[0] == '2026-Apertura'
    assert set(es.macro) == {'Goalkeeper', 'Forward', 'Defender', 'Midfielder'}
    assert set(es.pie) == {'right', 'left'}
    p = dict(zip(es.jugador, puestos.puesto_sics_csv(es)))
    assert p == {'AGUERRE LIMA WASHINGTON IMAR': 'Arquero', 'AREZO MARTINEZ DOUGLAS MATIAS': 'Delantero',
                 'ACOSTA BRIAM': 'Extremo', "ALVAREZ JOSE'": 'Lateral', 'ACOSTA FERNANDEZ MATEO ALEJANDRO': 'Central',
                 'ACOSTA LUCAS': 'Mediocentro', "ALBERTI JOSE'": 'Extremo'}
    # `Despejes` del export en español es `Claims`: solo el arquero la tiene
    arq = es.jugador == 'AGUERRE LIMA WASHINGTON IMAR'
    assert es.loc[arq, 'Claims'].iloc[0] > 0 and (es.loc[~arq, 'Claims'] == 0).all()


def test_encabezado_en_espanol_desconocido_falla():
    from uc_scout.ingest.sics_csv import traducir
    c = obtener('sics_csv', str(FIX_ES))
    c['filas'][0] = [*c['filas'][0][:-1], 'Columna nueva']
    with pytest.raises(ValueError, match='Columna nueva'):
        traducir(c)
