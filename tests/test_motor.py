"""Motor de scoring: la mecánica con un caso sintético de resultado conocido, y la
tubería de punta a punta con muestras reales (§5.18, §5.19, §5.21)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from uc_scout import puestos
from uc_scout.ingest import obtener
from uc_scout.ingest.sics_csv import parsear_temporada
from uc_scout.ingest.wyscout_liga import parsear as p_wy_liga
from uc_scout.scoring.motor import (_yaml, columnas_usadas, perfil_defecto, puntuar, repartir,
                                    temporada, vectores_puesto)

CFG = _yaml('indicadores_sics.yaml')
COLS = columnas_usadas(CFG)


def centrales(n=12, partidos=10, seed=0):
    """n centrales de una liga; el jugador 0 es mejor en todo lo de CB_004."""
    rng = np.random.default_rng(seed)
    filas = []
    for j in range(n):
        for p in range(partidos):
            f = {c: float(rng.poisson(3)) for c in COLS}
            f.update({'jugador': f'J{j}', 'liga': 'L', 'temporada': '2026', 'puesto': 'Central',
                      'minutos': 90.0})
            dd = rng.poisson(8)
            f['Defensive Duels'] = dd
            f['Defensive Duels Won'] = min(dd, rng.binomial(dd, 0.9 if j == 0 else 0.5))
            f['Tackles'] = 6
            f['Tackles Won'] = 6 if j == 0 else rng.binomial(6, 0.5)
            f['Suffered Dribbling'] = 0 if j == 0 else rng.poisson(2)
            f['Ball Recoveries'] = 12 if j == 0 else rng.poisson(5)
            f['Defensive Duels'] = dd + (6 if j == 0 else 0)
            f['Defensive Duels Won'] += 6 if j == 0 else 0
            filas.append(f)
    return pd.DataFrame(filas)


@pytest.fixture(scope='module')
def res():
    t = temporada(centrales(), 'jugador', 'liga', 'temporada', COLS)
    return puntuar(t, 'sics', umbral_minutos=600)


def test_el_mejor_queda_primero(res):
    c = res.criterios[res.criterios.criterio_id == 'CB_004'].set_index('jugador').score
    assert c.idxmax() == 'J0'
    assert c.between(0, 100).all()


def test_estados_y_cobertura(res):
    c = res.criterios[res.criterios.jugador == 'J0'].set_index('criterio_id')
    assert c.loc['CB_003', 'estado'] == 'no_mide'           # coordinación de línea (§5.16)
    assert c.loc['CB_001', 'estado'] == 'medido'              # con sus columnas del JSON, se mide
    assert not (res.criterios.estado == 'sin_indicadores_aun').any()   # SICS completo
    assert c.loc['CB_004', 'estado'] == 'medido'
    p = res.perfiles[res.perfiles.jugador == 'J0'].set_index('perfil')
    assert set(p.index) == {'central_area', 'central_espacios', 'central_defecto'}
    pesos = _yaml('perfiles.yaml')['perfiles']['central_area']['pesos']
    medibles = set(c.index[c.estado != 'no_mide'])
    medidos = c.index[c.estado == 'medido']
    total = sum(pesos[k] for k in medibles)
    # el peso de lo que SICS no mide se reparte entre lo que sí (§5.18)
    assert p.loc['central_area', 'cobertura'] == pytest.approx(sum(pesos[k] for k in medidos) / total)
    assert p.loc['central_area', 'peso_medible'] == pytest.approx(total)
    assert (res.perfiles.puntos <= 100 * res.perfiles.cobertura + 1e-9).all()


@pytest.mark.parametrize('proveedor', ['sics', 'wyscout'])
def test_reparto_del_peso_no_medible(proveedor):
    mapeo = _yaml(f'mapeo_{proveedor}.yaml')['criterios']
    medibles = {cid for cid, m in mapeo.items() if m['fidelidad'] != 'no mide'}
    perfiles = _yaml('perfiles.yaml')['perfiles']
    for puesto in _yaml('criterios.yaml')['puestos']:
        for pid, (w, medible) in vectores_puesto(puesto, perfiles, medibles).items():
            assert w.sum() == pytest.approx(1)
            assert set(w.index[w > 0]) <= medibles             # lo no medible pesa 0
            assert 0 < medible <= 1
    # proporcional: entre dos criterios medibles se conserva la razón que puso el club
    w, medible = repartir(perfiles['extremo_profundo']['pesos'], medibles)
    orig = perfiles['extremo_profundo']['pesos']
    assert w['WG_013'] / w['WG_006'] == pytest.approx(orig['WG_013'] / orig['WG_006'])
    if proveedor == 'sics':
        assert medible == pytest.approx(0.45)                   # §4.10


def test_defecto_es_la_media_de_los_perfiles(res):
    p = res.perfiles.pivot_table(index='jugador', columns='perfil', values='puntos')
    assert np.allclose(p.central_defecto, (p.central_area + p.central_espacios) / 2)


def test_hueco_del_grupo_se_reparte_y_el_del_jugador_no():
    """Sin dato en TODO el grupo (sin JSON de la liga) → sale del vector, como lo que
    el proveedor no mide: cobertura 1 y la media vuelve a 50. Sin dato en UN jugador
    → cuenta 0 y le baja la cobertura (decidido el 2026-10-25, §5.18)."""
    d = centrales()
    d[['Defensive Actions in Own Box', 'Defensive Duels in Own Box',
       'Defensive Duels Won in Own Box']] = np.nan            # CB_001 sin dato en todos
    r = puntuar(temporada(d, 'jugador', 'liga', 'temporada', COLS), 'sics', umbral_minutos=0)
    assert (r.criterios[r.criterios.criterio_id == 'CB_001'].estado == 'sin_dato').all()
    p = r.perfiles[r.perfiles.perfil == 'central_area']
    assert np.allclose(p.cobertura, 1)
    w = _yaml('perfiles.yaml')['perfiles']['central_area']['pesos']
    medibles = {c for c, m in _yaml('mapeo_sics.yaml')['criterios'].items() if m['fidelidad'] != 'no mide'}
    total = sum(v for k, v in w.items() if k in medibles)
    assert np.allclose(p.peso_grupo, 1 - w['CB_001'] / total)
    assert p.puntos.mean() == pytest.approx(50, abs=3)
    pd_ = r.perfiles.pivot_table(index='jugador', columns='perfil', values='puntos')
    assert np.allclose(pd_.central_defecto, (pd_.central_area + pd_.central_espacios) / 2)

    d = centrales()
    d.loc[d.jugador == 'J3', 'Defensive Actions in Own Box'] = np.nan   # solo un jugador
    r = puntuar(temporada(d, 'jugador', 'liga', 'temporada', COLS), 'sics', umbral_minutos=0)
    p = r.perfiles[r.perfiles.perfil == 'central_area'].set_index('jugador')
    assert p.loc['J3', 'cobertura'] < 0.99 and np.allclose(p.drop('J3').cobertura, 1)
    assert np.allclose(p.peso_grupo, 1)


def test_indicador_sin_dato_en_el_grupo_sale_del_criterio(monkeypatch):
    """Con `hueco_de_grupo: quitar_indicador` (Wyscout), una columna que la liga no
    trae (vacía en TODO el grupo) quita solo los indicadores que la usan y el
    criterio se calcula con los demás (2026-10-31). Sin esa opción (SICS) el
    criterio entero queda sin dato. Si falta en UN jugador, su criterio sin dato."""
    d = centrales()
    d['Ball Recoveries'] = np.nan                            # 1 de los 6 indicadores de CB_004
    r = puntuar(temporada(d, 'jugador', 'liga', 'temporada', COLS), 'sics', umbral_minutos=0)
    assert (r.criterios[r.criterios.criterio_id == 'CB_004'].estado == 'sin_dato').all()

    from uc_scout.scoring import motor
    leer = motor._yaml
    monkeypatch.setattr(motor, '_yaml', lambda n: {**leer(n), 'hueco_de_grupo': 'quitar_indicador'}
                        if n == 'indicadores_sics.yaml' else leer(n))
    r = puntuar(temporada(d, 'jugador', 'liga', 'temporada', COLS), 'sics', umbral_minutos=0)
    c = r.criterios[r.criterios.criterio_id == 'CB_004'].set_index('jugador')
    assert (c.estado == 'medido').all()
    i = r.indicadores[r.indicadores.criterio_id == 'CB_004']
    assert i[i.indicador == 'recuperaciones_90'].hueco_grupo.all()
    assert not i[i.indicador != 'recuperaciones_90'].hueco_grupo.any()
    resto = i[i.indicador != 'recuperaciones_90'].groupby('jugador').percentil.mean()
    assert np.allclose(c.score.reindex(resto.index), resto)
    assert c.score.idxmax() == 'J0'

    d = centrales()
    d.loc[d.jugador == 'J3', 'Ball Recoveries'] = np.nan     # solo un jugador
    r = puntuar(temporada(d, 'jugador', 'liga', 'temporada', COLS), 'sics', umbral_minutos=0)
    c = r.criterios[r.criterios.criterio_id == 'CB_004'].set_index('jugador')
    assert c.loc['J3', 'estado'] == 'sin_dato' and (c.drop('J3').estado == 'medido').all()


def test_umbral_y_nulos():
    d = centrales()
    d.loc[d.jugador == 'J1', 'minutos'] = 10.0              # 100' en total: no evaluable
    d.loc[(d.jugador == 'J2') & (d.index % 10 == 0), 'Suffered Dribbling'] = np.nan
    r = puntuar(temporada(d, 'jugador', 'liga', 'temporada', COLS), 'sics', umbral_minutos=600)
    assert 'J1' not in set(r.criterios.jugador)
    j2 = r.criterios[(r.criterios.jugador == 'J2') & (r.criterios.criterio_id == 'CB_004')]
    assert j2.estado.item() == 'sin_dato'                  # un partido sin dato anula el criterio


def test_trazabilidad(res):
    for d in (res.indicadores, res.criterios, res.perfiles):
        assert (d.proveedor == 'sics').all()
        assert d.version_config.nunique() == 1


def test_muestra_real_sics_de_punta_a_punta():
    """CSV de temporada (muestra de la Serie A): sin las métricas del JSON, sus 15
    criterios quedan sin dato en todo el grupo y el resto se puntúa."""
    f = Path(__file__).parent / 'fixtures' / 'sics_temporada' / 'sics_temporada_LIGAPRO-SERIE-A_2026_muestra.csv'
    d = parsear_temporada(obtener('sics_csv', str(f)))
    d = d[~d.sin_minutos].assign(puesto=lambda x: puestos.puesto_sics_csv(x))
    solo_json = set(CFG['solo_json'])
    t = temporada(d.drop(columns='jugador').rename(columns={'jugador_id': 'jugador'}),
                  'jugador', 'liga', 'temporada', COLS - solo_json)
    t[sorted(solo_json)] = float('nan')
    r = puntuar(t, 'sics', umbral_minutos=0)
    assert set(r.criterios.jugador) == set(t[t.puesto.notna()].jugador)
    assert r.perfiles.cobertura.between(0, 1).all()
    cb = r.criterios[r.criterios.criterio_id == 'CB_001']
    assert len(cb) and (cb.estado == 'sin_dato').all()          # defensa de área: necesita el JSON
    assert (r.criterios[r.criterios.criterio_id == 'CB_004'].estado == 'medido').any()


def test_muestra_real_wyscout_de_punta_a_punta():
    """Export de liga (muestra de 9 jugadores de la Serie A)."""
    cols = columnas_usadas(_yaml('indicadores_wyscout.yaml'))
    f = Path(__file__).parent / 'fixtures' / 'wyscout_liga' / 'wyscout_liga_ECUADOR-SERIE-A_2026_2026-05-23.xlsx'
    w = p_wy_liga(obtener('wyscout_liga', str(f)))
    w = w[w.minutos > 0].rename(columns={'liga': 'competicion'})
    claves = ['jugador_id', 'competicion', 'temporada']
    mp = puestos.minutos_por_puesto_wyscout(w, claves)
    t = temporada(w.assign(**{c: w.get(c, float('nan')) for c in cols - set(w)}), *claves, cols, minutos_puesto=mp)
    r = puntuar(t, 'wyscout', umbral_minutos=0)
    assert len(r.perfiles) and r.perfiles.cobertura.between(0, 1).all()
    assert set(r.criterios.jugador) == set(t[t.puesto.notna()].jugador)


def test_nombre_del_perfil_por_defecto():
    assert perfil_defecto('3 altura') == 'tres_altura_defecto'
    assert perfil_defecto('2 altura') == 'dos_altura_defecto'
    assert perfil_defecto('Central') == 'central_defecto'
    ids = set(_yaml('perfiles.yaml')['perfiles'])
    for puesto in _yaml('criterios.yaml')['puestos']:
        assert perfil_defecto(puesto) not in ids


def test_sin_umbral_por_defecto_entran_todos(monkeypatch):
    """Sin umbral (config/filtros.yaml): entra todo el que tenga puesto y algún minuto;
    con 0 minutos no hay tasa por 90 y queda fuera."""
    import uc_scout.scoring.motor as M
    real = M._yaml
    monkeypatch.setattr(M, '_yaml', lambda n: {'umbral_minutos': {'activo': False, 'minimo': 600}}
                        if n == 'filtros.yaml' else real(n))
    d = centrales()
    d.loc[d.jugador == 'J1', 'minutos'] = 10.0                # 100' en la temporada
    d.loc[d.jugador == 'J2', 'minutos'] = 0.0
    r = puntuar(temporada(d, 'jugador', 'liga', 'temporada', COLS), 'sics')
    assert 'J1' in set(r.perfiles.jugador)
    assert 'J2' not in set(r.perfiles.jugador)


def test_config_real_sin_umbral():
    import uc_scout.scoring.motor as M
    assert M._yaml('filtros.yaml')['umbral_minutos']['activo'] is False
