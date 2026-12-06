"""Pipeline en lote y dashboard (§5.13).

  · el pipeline lee el CSV de temporada de SICS y los exports de Wyscout y escribe
    lo que el dashboard lee;
  · el dashboard se prueba sobre la Serie A real (data/raw), pasada por el pipeline;
  · el dashboard recorre todos los puestos, perfiles y proveedores sin error.
"""
import importlib
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

from uc_scout import pipeline
from uc_scout.rutas import RAW


FIX_SICS = Path(__file__).parent / 'fixtures' / 'sics_temporada' / 'sics_temporada_LIGAPRO-SERIE-A_2026_muestra.csv'
FIX_WY = Path(__file__).parent / 'fixtures' / 'wyscout_liga' / 'wyscout_liga_ECUADOR-SERIE-A_2026_2026-05-23.xlsx'


def test_pipeline_sobre_la_muestra(tmp_path):
    raw = tmp_path / 'raw'
    (raw / 'sics').mkdir(parents=True)
    (raw / 'wyscout_liga').mkdir()
    shutil.copy(FIX_SICS, raw / 'sics')
    shutil.copy(FIX_WY, raw / 'wyscout_liga')
    man = pipeline.ejecutar(raw, tmp_path / 'proc', umbral=0)
    assert man['proveedores']['sics']['evaluables'] == 10
    assert man['proveedores']['wyscout']['evaluables'] == 9
    for prov in ('sics', 'wyscout'):
        for nivel in ('indicadores', 'criterios', 'perfiles', 'jugadores', 'temporada', 'partidos'):
            assert (tmp_path / 'proc' / f'{prov}_{nivel}.parquet').exists()
    assert json.loads((tmp_path / 'proc' / 'manifiesto.json').read_text())['version_config'] == man['version_config']
    # tabla maestra: Londoño enlazado entre los dos proveedores por equipo y temporada (§4.6)
    m = pd.read_parquet(tmp_path / 'proc' / 'maestra.parquet').set_index('jugador_wyscout')
    fila = m.loc['liga:Universidad Católica/A. Londoño']
    assert (fila.sics_id, fila.metodo) == ("LONDONO AZARIAS ('01)", 'auto')


def test_lado_a_lado_y_traza(liga_real):
    from uc_scout.app import datos
    salida = liga_real
    a, b = datos.cargar('sics', salida), datos.cargar('wyscout', salida)
    m = datos.maestra(salida)
    centrales = a.perfiles[a.perfiles.puesto == 'Central'].jugador.unique()
    j = next(x for x in centrales if datos.en_los_otros('sics', x, m))
    jo = datos.en_los_otros('sics', j, m)[0]
    lado = datos.lado_a_lado(a, j, b, jo, '2026')
    assert {'SICS', 'Wyscout'} <= set(lado.columns)
    # CB_010 (ABP ofensivo) solo lo mide SICS: no se rellena con el otro (§5.2)
    x = lado.set_index('criterio_id')
    assert pd.notna(x.SICS['CB_010']) and pd.isna(x.Wyscout['CB_010'])
    tz = datos.traza(a, j, 'LIGAPRO SERIE A', '2026', 'CB_004')
    total = tz.iloc[-1]
    assert total.partido == 'TOTAL TEMPORADA'
    t = a.temporada.set_index('jugador').loc[j]
    assert total.minutos == t.minutos


SERIE_A = [RAW / 'sics' / 'sics_temporada_LIGAPRO-SERIE-A_2026_completa.csv',
           RAW / 'wyscout_liga' / 'wyscout_liga_ECUADOR-SERIE-A_2026_2026-12-04_v1.xlsx']


@pytest.fixture(scope='module')
def liga_real(tmp_path_factory):
    """La Serie A de Ecuador real (SICS y Wyscout) pasada por el pipeline. Los datos
    de data/raw no están en git: sin ellos, estos tests se saltan."""
    if not all(f.exists() for f in SERIE_A):
        pytest.skip('faltan los datos de la Serie A en data/raw')
    raw = tmp_path_factory.mktemp('raw')
    for f in SERIE_A:
        (raw / f.parent.name).mkdir(exist_ok=True)
        shutil.copy(f, raw / f.parent.name)
    salida = tmp_path_factory.mktemp('processed')
    pipeline.ejecutar(raw, salida)
    return salida


def test_dashboard_todas_las_pestanas(liga_real, monkeypatch):
    st = pytest.importorskip('streamlit.testing.v1')
    salida = liga_real
    monkeypatch.setenv('UC_SCOUT_PROCESSED', str(salida))
    from uc_scout.app import datos
    importlib.reload(datos)
    at = st.AppTest.from_file('../src/uc_scout/app/app.py', default_timeout=60).run()
    assert not at.exception
    assert [x.label for x in at.tabs] == ['Ranking', 'Ficha del jugador', 'Parecidos', 'Cobertura',
                                          'Configuración']           # todas, siempre (2026-12-06)
    # valor y contrato: visibles y filtrables cuando hay datos (2026-12-05)
    assert 'Valor de mercado máximo (€)' in [x.label for x in at.sidebar.select_slider]
    assert 'Contrato vence' in [x.label for x in at.sidebar.selectbox]
    assert any('puntos' in df.value for df in at.dataframe)          # el ranking sí está


def test_dashboard_pesos_de_liga_editables(liga_real, monkeypatch):
    """Pestaña Configuración (2026-12-06): un peso cambiado se usa en el ajuste, la
    referencia queda en 1 y «Restaurar» vuelve a los del club."""
    st = pytest.importorskip('streamlit.testing.v1')
    salida = liga_real
    monkeypatch.setenv('UC_SCOUT_PROCESSED', str(salida))
    from uc_scout.app import datos
    from uc_scout.scoring import contexto
    importlib.reload(datos)
    cfg = contexto.config()
    otra = next(l for l, v in cfg['ligas'].items() if v.get('factor') and l != cfg['referencia'])
    at = st.AppTest.from_file('../src/uc_scout/app/app.py', default_timeout=60).run()
    entrada = next(x for x in at.number_input if x.label == otra)
    entrada.set_value(0.3).run()
    assert not at.exception
    tabla = next(df.value for df in at.dataframe if 'Peso en uso' in df.value)
    assert tabla.set_index('Liga').loc[otra, 'Peso en uso'] == pytest.approx(0.3)
    assert tabla.set_index('Liga').loc[cfg['referencia'], 'Peso en uso'] == 1
    # se guarda: una sesión nueva (recargar la página) lo sigue viendo
    assert (salida / 'pesos_liga_dashboard.json').exists()
    at = st.AppTest.from_file('../src/uc_scout/app/app.py', default_timeout=60).run()
    assert next(x for x in at.number_input if x.label == otra).value == pytest.approx(0.3)
    guardado = json.loads((salida / 'pesos_liga_dashboard.json').read_text(encoding='utf-8'))
    assert guardado['pesos_club'][otra] == pytest.approx(cfg['ligas'][otra]['factor'])   # los dos juegos
    assert guardado['pesos_actualizados'][otra] == pytest.approx(0.3)
    assert guardado['pesos_actualizados'][cfg['referencia']] == 1
    assert set(guardado['pesos_club']) == set(guardado['pesos_actualizados'])
    next(b for b in at.button if b.label.startswith('Restaurar')).click().run()
    guardado = json.loads((salida / 'pesos_liga_dashboard.json').read_text(encoding='utf-8'))
    assert guardado['pesos_actualizados'] == guardado['pesos_club']
    tabla = next(df.value for df in at.dataframe if 'Peso en uso' in df.value)
    assert tabla.set_index('Liga').loc[otra, 'Peso en uso'] == pytest.approx(cfg['ligas'][otra]['factor'])


def test_dashboard_jugador_elegido_compartido(liga_real, monkeypatch):
    """Un solo jugador elegido (2026-12-06): el buscador del ranking lo elige si hay un
    solo resultado, y la ficha y parecidos se siguen entre sí."""
    st = pytest.importorskip('streamlit.testing.v1')
    salida = liga_real
    monkeypatch.setenv('UC_SCOUT_PROCESSED', str(salida))
    from uc_scout.app import datos
    importlib.reload(datos)
    at = st.AppTest.from_file('../src/uc_scout/app/app.py', default_timeout=60).run()
    assert not at.exception
    ficha = lambda: next(s for s in at.selectbox if s.key == 'ficha')
    ref = lambda: next(s for s in at.selectbox if s.key == 'ref')
    otro = ficha().options[3]
    nombre = otro                                  # la opción ya es la etiqueta (nombre)
    at.text_input(key='busca_jugador').set_value(nombre.lower()).run()
    assert not at.exception
    tabla = next(df.value for df in at.dataframe if 'puntos' in df.value and 'nombre' in df.value)
    assert set(tabla.nombre) == {nombre}           # filtra la tabla, sin mayúsculas
    assert ficha().value == ref().value and ficha().format_func(ficha().value) == nombre
    id_a = ficha().value
    at.text_input(key='busca_jugador').set_value(ficha().options[7]).run()
    id_b = ficha().value
    assert id_b != id_a
    at.text_input(key='busca_jugador').set_value('').run()
    ficha().set_value(id_a).run()                  # elegir en la ficha → parecidos lo sigue
    assert not at.exception and ref().value == id_a
    ref().set_value(id_b).run()                    # y al revés
    assert not at.exception and ficha().value == id_b


def test_dashboard_recorre_todo(liga_real, monkeypatch):
    st = pytest.importorskip('streamlit.testing.v1')
    salida = liga_real
    monkeypatch.setenv('UC_SCOUT_PROCESSED', str(salida))
    from uc_scout.app import datos
    importlib.reload(datos)
    at = st.AppTest.from_file('../src/uc_scout/app/app.py', default_timeout=60).run()
    assert not at.exception
    assert 'Valor de mercado máximo (€)' in [x.label for x in at.sidebar.select_slider]   # filtro de costo (§5.9)
    for prov in ('sics', 'wyscout'):
        at.sidebar.radio[0].set_value(prov).run()
        for puesto in [p for p in datos.catalogo()['orden'] if p in at.sidebar.selectbox[1].options]:
            at.sidebar.selectbox[1].set_value(puesto).run()
            for perfil in datos.perfiles_de(puesto):
                at.sidebar.selectbox[2].set_value(perfil).run()
                assert not at.exception, (prov, puesto, perfil, at.exception)
            # parecidos según el perfil del club (ya corrió con cada perfil), y solo su liga
            assert not at.exception, (prov, puesto, 'parecidos', at.exception)
            at.main.toggle[0].set_value(True).run()
            assert not at.exception, (prov, puesto, 'parecidos solo su liga', at.exception)
            at.main.toggle[0].set_value(False).run()
        # comparar entre ligas
        at.sidebar.toggle[0].set_value(True).run()
        assert not at.exception and any('puntos_ajustados' in df.value for df in at.dataframe)
        at.sidebar.toggle[0].set_value(False).run()
    importlib.reload(datos)
