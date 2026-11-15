"""Pipeline en lote, liga de demostración y dashboard (§5.13).

  · el pipeline empareja JSON y CSV por id de partido y escribe lo que el
    dashboard lee;
  · la demo pasa por el mismo motor y queda marcada como sintética;
  · el dashboard recorre todos los puestos, perfiles y proveedores sin error.
"""
import importlib
import json
import shutil

import pandas as pd
import pytest

from uc_scout import demo, pipeline
from uc_scout.rutas import DATA


def test_id_partido_y_emparejado():
    assert pipeline.id_partido('sics_json_ligapro-a_2026_5797668.json') == '5797668'
    assert pipeline.id_partido('sics_csv_ligapro-a_2026_5797668_uc.csv') == '5797668'
    assert pipeline.id_partido('suelto.json') == 'suelto'
    pares = pipeline.emparejar(['sics_json_l_2026_1.json', 'sics_json_l_2026_2.json'],
                               ['sics_csv_l_2026_1_a.csv', 'sics_csv_l_2026_1_b.csv'])
    assert pares == {'sics_json_l_2026_1.json': ['sics_csv_l_2026_1_a.csv', 'sics_csv_l_2026_1_b.csv'],
                     'sics_json_l_2026_2.json': []}


def test_pipeline_sobre_la_muestra(tmp_path):
    raw = tmp_path / 'raw'
    (raw / 'sics').mkdir(parents=True)
    (raw / 'wyscout').mkdir()
    shutil.copy(DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json', raw / 'sics' / 'sics_json_ligapro-a_2026_5797668.json')
    shutil.copy(DATA / 'SICS.tv-players J24.csv', raw / 'sics' / 'sics_csv_ligapro-a_2026_5797668_uc.csv')
    shutil.copy(DATA / 'Player stats A. Londoño - Wyscout.xlsx', raw / 'wyscout')
    man = pipeline.ejecutar(raw, tmp_path / 'proc', umbral=0)
    assert man['sintetico'] is False
    sics = man['proveedores']['sics']
    assert {k: sics[k] for k in ('partidos', 'con_csv', 'sin_csv', 'evaluables')} == \
        {'partidos': 1, 'con_csv': 1, 'sin_csv': [], 'evaluables': 31}
    # 12 puestos del CSV y 19 del sistema + casilla del JSON (4 marcados dudosos)
    assert sics['origen_puesto'] == {'csv': 12, 'casilla': 10, 'heredado': 5,
                                     'casilla_dudoso': 2, 'heredado_dudoso': 2}
    assert man['proveedores']['wyscout']['evaluables'] == 1
    for prov in ('sics', 'wyscout'):
        for nivel in ('indicadores', 'criterios', 'perfiles', 'jugadores', 'temporada', 'partidos'):
            assert (tmp_path / 'proc' / f'{prov}_{nivel}.parquet').exists()
    assert json.loads((tmp_path / 'proc' / 'manifiesto.json').read_text())['version_config'] == man['version_config']
    # tabla maestra: Londoño enlazado entre los dos proveedores (§4.6)
    m = pd.read_parquet(tmp_path / 'proc' / 'maestra.parquet')
    assert m.set_index('jugador_wyscout').metodo['A. Londoño'] == 'auto'
    # trazabilidad: la suma por partido reproduce la temporada (§5.15)
    pp = pd.read_parquet(tmp_path / 'proc' / 'sics_partidos.parquet')
    assert len(pp) == 31 and pp.partido.str.contains('5797668').all()


def test_lado_a_lado_y_traza(liga_demo):
    from uc_scout.app import datos
    salida, _ = liga_demo
    a, b = datos.cargar('sics', salida), datos.cargar('wyscout', salida)
    j = a.perfiles[a.perfiles.puesto == 'Central'].jugador.iloc[0]
    jo = datos.en_el_otro('sics', j, datos.maestra(salida))
    lado = datos.lado_a_lado(a, j, b, jo, '2026')
    assert {'SICS', 'Wyscout'} <= set(lado.columns)
    # CB_006 solo Wyscout, CB_010 solo SICS: nada se rellena con el otro (§5.2)
    x = lado.set_index('criterio_id')
    assert pd.isna(x.SICS['CB_006']) and pd.notna(x.Wyscout['CB_006'])
    assert pd.notna(x.SICS['CB_010']) and pd.isna(x.Wyscout['CB_010'])
    tz = datos.traza(a, j, 'DEMO · sintético', '2026', 'CB_004')
    total = tz.iloc[-1]
    assert total.partido == 'TOTAL TEMPORADA'
    t = a.temporada.set_index('jugador').loc[j]
    assert total.minutos == t.minutos


def test_json_sin_csv_toma_el_puesto_del_sistema(tmp_path):
    (tmp_path / 'sics').mkdir()
    shutil.copy(DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json', tmp_path / 'sics' / 'sics_json_l_2026_9.json')
    tabla, _, info, _ = pipeline.tabla_sics(tmp_path / 'sics')
    assert info['sin_csv'] == ['sics_json_l_2026_9.json']
    assert tabla.puesto.notna().all()
    assert not (tabla.origen_puesto == 'csv').any()


@pytest.fixture(scope='module')
def liga_demo(tmp_path_factory):
    salida = tmp_path_factory.mktemp('demo')
    man = demo.ejecutar(salida)
    return salida, man


def test_demo_marcada_y_coherente(liga_demo):
    salida, man = liga_demo
    assert man['sintetico'] is True
    for prov in ('sics', 'wyscout'):
        per = pd.read_parquet(salida / f'{prov}_perfiles.parquet')
        cri = pd.read_parquet(salida / f'{prov}_criterios.parquet')
        assert per.liga.unique().tolist() == [demo.LIGA]
        assert per.puntos.between(0, 100).all()
        assert set(per.puesto) == set(demo.PLANTILLA)
        # todo lo medible tiene dato en una liga completa
        assert not cri.estado.isin(['sin_indicadores_aun']).any()
        assert (cri[cri.estado != 'no_mide'].estado == 'medido').mean() > 0.95


def test_dashboard_solo_ranking_por_defecto(liga_demo, monkeypatch):
    st = pytest.importorskip('streamlit.testing.v1')
    salida, _ = liga_demo
    monkeypatch.setenv('UC_SCOUT_PROCESSED', str(salida))
    monkeypatch.delenv('UC_SCOUT_PESTANAS', raising=False)
    monkeypatch.delenv('UC_SCOUT_MERCADO', raising=False)
    from uc_scout.app import datos
    importlib.reload(datos)
    at = st.AppTest.from_file('../src/uc_scout/app/app.py', default_timeout=60).run()
    assert not at.exception
    assert len(at.tabs) == 0                       # sin barra de pestañas
    assert not any('parecidos' in h.value.lower() for h in at.header)
    assert not any('Valor' in x.label for x in at.sidebar.slider)   # mercado oculto
    assert not any(c in df.value for df in at.dataframe for c in ('valor_eur', 'contrato_hasta'))
    assert any('puntos' in df.value for df in at.dataframe)          # el ranking sí está


def test_dashboard_recorre_todo(liga_demo, monkeypatch):
    st = pytest.importorskip('streamlit.testing.v1')
    salida, _ = liga_demo
    monkeypatch.setenv('UC_SCOUT_PROCESSED', str(salida))
    monkeypatch.setenv('UC_SCOUT_PESTANAS', 'todas')
    monkeypatch.setenv('UC_SCOUT_MERCADO', '1')
    from uc_scout.app import datos
    importlib.reload(datos)
    at = st.AppTest.from_file('../src/uc_scout/app/app.py', default_timeout=60).run()
    assert not at.exception
    assert 'sintética' in at.error[0].value
    assert 'Valor de mercado máximo (M€)' in [x.label for x in at.sidebar.slider]   # filtro de costo (§5.9)
    for prov in ('sics', 'wyscout'):
        at.sidebar.radio[0].set_value(prov).run()
        for puesto in demo.PLANTILLA:
            at.sidebar.selectbox[2].set_value(puesto).run()
            for perfil in datos.perfiles_de(puesto):
                at.sidebar.selectbox[3].set_value(perfil).run()
                assert not at.exception, (prov, puesto, perfil, at.exception)
            # parecidos: por indicadores (defecto, ya corrió) y por criterios ponderados por perfil
            assert not at.exception, (prov, puesto, 'parecidos', at.exception)
            at.main.radio[0].set_value('Criterios (línea base)').run()
            at.main.toggle[0].set_value(True).run()
            assert not at.exception, (prov, puesto, 'parecidos criterios', at.exception)
            at.main.toggle[0].set_value(False).run()
            at.main.radio[0].set_value('Indicadores').run()
        # comparar entre ligas: la demo no tiene factor → todo fuera, con aviso y sin error
        at.sidebar.toggle[0].set_value(True).run()
        assert not at.exception and any('sin alias' in w.value for w in at.warning)
        at.sidebar.toggle[0].set_value(False).run()
    importlib.reload(datos)
