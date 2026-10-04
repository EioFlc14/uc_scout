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
    assert man['proveedores']['sics'] == {'partidos': 1, 'con_csv': 1, 'sin_csv': [], 'evaluables': 12}
    assert man['proveedores']['wyscout']['evaluables'] == 1
    for prov in ('sics', 'wyscout'):
        for nivel in ('indicadores', 'criterios', 'perfiles', 'jugadores', 'temporada'):
            assert (tmp_path / 'proc' / f'{prov}_{nivel}.parquet').exists()
    assert json.loads((tmp_path / 'proc' / 'manifiesto.json').read_text())['version_config'] == man['version_config']


def test_json_sin_csv_no_tiene_puesto(tmp_path):
    (tmp_path / 'sics').mkdir()
    shutil.copy(DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json', tmp_path / 'sics' / 'sics_json_l_2026_9.json')
    tabla, _, info = pipeline.tabla_sics(tmp_path / 'sics')
    assert info['sin_csv'] == ['sics_json_l_2026_9.json']
    assert tabla.puesto.isna().all()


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


def test_dashboard_recorre_todo(liga_demo, monkeypatch):
    st = pytest.importorskip('streamlit.testing.v1')
    salida, _ = liga_demo
    monkeypatch.setenv('UC_SCOUT_PROCESSED', str(salida))
    from uc_scout.app import datos
    importlib.reload(datos)
    at = st.AppTest.from_file('../src/uc_scout/app/app.py', default_timeout=60).run()
    assert not at.exception
    assert 'sintética' in at.error[0].value
    for prov in ('sics', 'wyscout'):
        at.sidebar.radio[0].set_value(prov).run()
        for puesto in demo.PLANTILLA:
            at.sidebar.selectbox[2].set_value(puesto).run()
            for perfil in datos.perfiles_de(puesto):
                at.sidebar.selectbox[3].set_value(perfil).run()
                assert not at.exception, (prov, puesto, perfil, at.exception)
            at.toggle[0].set_value(True).run()            # parecidos ponderados por perfil
            assert not at.exception, (prov, puesto, 'parecidos', at.exception)
            at.toggle[0].set_value(False).run()
    importlib.reload(datos)
