"""CSV de temporada de SICS (descargas de 2026-10-11) y su paso por el pipeline.

Fixture: 12 filas reales del CSV de Serie A 2026, con jugadores de la Cato que
también están en el JSON de muestra y dos traspasos (fila con minutos + fila vacía).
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
JSON = DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json'


@pytest.fixture(scope='module')
def ts():
    return parsear_temporada(obtener('sics_csv', str(FIX)))


def test_meta_desde_el_nombre():
    assert meta_temporada('sics_temporada_LIGA-PROFESIONAL-ARGENTINA_2026-Apertura_completa.csv') == \
        {'liga': 'LIGA PROFESIONAL ARGENTINA', 'temporada': '2026-Apertura'}
    with pytest.raises(ValueError):
        meta_temporada('Ecuador 1 Div 2026.csv')


def test_distingue_temporada_de_partido():
    crudo = obtener('sics_csv', str(DATA / 'SICS.tv-players J24.csv'))
    assert not es_de_temporada(crudo['filas'][0], crudo['filas'][1:])
    with pytest.raises(ValueError, match='por partido'):
        parsear_temporada(crudo)
    c = obtener('sics_csv', str(FIX))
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


def _raw(tmp_path, minutos_como_json=False):
    raw = tmp_path / 'raw'
    (raw / 'sics').mkdir(parents=True)
    (raw / 'wyscout').mkdir()
    destino = raw / 'sics' / FIX.name
    shutil.copy(FIX, destino)
    shutil.copy(JSON, raw / 'sics' / 'sics_json_LIGAPRO-SERIE-A_2026_5797668.json')
    if minutos_como_json:
        # la temporada de Londoño = su único partido con JSON: los JSON cubren su temporada
        d = pd.read_csv(destino, dtype=str, keep_default_na=False)
        d.loc[d.Players == 'LONDONO AZARIAS', 'Play Time'] = '55'
        d.to_csv(destino, index=False)
    return raw


def test_la_temporada_manda_y_las_derivadas_esperan_cobertura(tmp_path):
    man = pipeline.ejecutar(_raw(tmp_path), tmp_path / 'proc', umbral=0)
    s = man['proveedores']['sics']
    assert s['evaluables'] == 10                        # las 10 filas con minutos
    t = pd.read_parquet(tmp_path / 'proc' / 'sics_temporada.parquet')
    # el JSON de la misma liga y temporada no se suma encima: solo claves del CSV
    assert t.jugador.str.contains(r"\('\d\d\)$").all()
    assert s['derivadas_desde_json'] == {'LIGAPRO SERIE A 2026': 0}
    c = pd.read_parquet(tmp_path / 'proc' / 'sics_criterios.parquet')
    lo = c[c.jugador == "LONDONO AZARIAS ('01)"].set_index('criterio_id')
    assert lo.estado['WG_003'] == 'sin_dato'            # solo derivadas: el CSV no las tiene
    assert lo.estado['WG_006'] == 'medido'


def test_derivadas_del_json_si_cubre_la_temporada(tmp_path):
    man = pipeline.ejecutar(_raw(tmp_path, minutos_como_json=True), tmp_path / 'proc', umbral=0)
    assert man['proveedores']['sics']['derivadas_desde_json'] == {'LIGAPRO SERIE A 2026': 1}
    c = pd.read_parquet(tmp_path / 'proc' / 'sics_criterios.parquet')
    assert c.set_index(['jugador', 'criterio_id']).estado[("LONDONO AZARIAS ('01)", 'WG_003')] == 'medido'
    # trazabilidad: fila de temporada + el partido del JSON, que solo aporta derivadas y sin minutos
    pp = pd.read_parquet(tmp_path / 'proc' / 'sics_partidos.parquet')
    lo = pp[pp.jugador == "LONDONO AZARIAS ('01)"]
    assert len(lo) == 2 and lo.minutos.sum() == 55
    assert lo.partido.str.contains('solo derivadas').sum() == 1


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


def test_maestra_por_temporada_con_traspaso_y_carpeta(ts):
    # Wyscout: Luna juega en Delfín (carpeta) y antes en Aucas; Londoño en la Cato
    def partidos(jid, nombre, carpeta, equipo, n):
        return pd.DataFrame({'jugador_id': jid, 'jugador_wyscout': nombre, 'carpeta': carpeta,
                             'fecha': pd.date_range('2026-03-01', periods=n, freq='7D'),
                             'local': equipo, 'visitante': [f'Rival {i}' for i in range(n)]})
    wy = pd.concat([partidos('Delfin/D. Luna', 'D. Luna', 'Delfin', 'Delfín', 6),
                    partidos('UniversidadCatolica/A. Londoño', 'A. Londoño', 'UniversidadCatolica',
                             'Universidad Católica', 5),
                    partidos('Barcelona/X. Nadie', 'X. Nadie', 'Barcelona', 'Barcelona', 4)])
    wy['temporada'] = '2026'
    m = maestra.construir_por_temporada(ts, wy, manual={}).set_index('jugador_wyscout')
    assert m.loc['Delfin/D. Luna', 'sics_id'] == "LUNA DANNY ('91)"    # enlaza por la fila vacía de Delfín
    assert m.loc['UniversidadCatolica/A. Londoño', 'sics_id'] == "LONDONO AZARIAS ('01)"
    assert m.loc['Barcelona/X. Nadie', 'metodo'] == 'sin_enlace'


def test_wyscout_mismo_nombre_en_dos_carpetas(tmp_path):
    src = DATA / 'Player stats A. Londoño - Wyscout.xlsx'
    for eq in ('EquipoA', 'EquipoB'):
        (tmp_path / eq).mkdir()
        shutil.copy(src, tmp_path / eq / 'Player stats A. Londoño.xlsx')
    wy, jug, info = pipeline.tabla_wyscout(tmp_path)
    assert info['jugadores'] == 2
    assert sorted(wy.jugador_id.unique()) == ['EquipoA/A. Londoño', 'EquipoB/A. Londoño']
    assert (wy.jugador_wyscout == 'A. Londoño').all()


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
