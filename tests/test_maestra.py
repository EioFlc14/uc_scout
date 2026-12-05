"""Tabla maestra sobre la muestra: A. Londoño (Wyscout) ↔ LONDONO AZARIAS (SICS)."""
import pandas as pd
import pytest

from uc_scout.ingest import obtener
from uc_scout.ingest.sics_json import parsear as p_json
from uc_scout.ingest.wyscout_xlsx import parsear as p_wy
from uc_scout.maestra import construir, mismo_equipo, mismo_jugador
from uc_scout.rutas import DATA


@pytest.fixture(scope='module')
def datos():
    p = p_json(obtener('sics', str(DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json')))
    ps = pd.DataFrame([{'partido_id': p.partido['partido_id'], 'fecha': p.partido['fecha'],
                        'local': p.partido['local'], 'visitante': p.partido['visitante']}])
    wy = p_wy(obtener('wyscout', str(DATA / 'Player stats A. Londoño - Wyscout.xlsx')))
    return ps, p.alineaciones, wy


def test_reglas_de_nombre():
    assert mismo_equipo('LIBERTAD FC', 'Libertad')
    assert mismo_equipo('UNIVERSIDAD CATOLICA', 'Universidad Católica')
    assert not mismo_equipo('LIBERTAD FC', 'Universidad Católica')
    assert mismo_jugador('A. Londoño', 'LONDONO', 'AZARIAS')
    assert mismo_jugador('J. Mina', 'MINA JARA', 'JONNATHAN GABRIEL')
    assert not mismo_jugador('B. Londoño', 'LONDONO', 'AZARIAS')
    assert not mismo_jugador('A. Londoño', 'LOPEZ PEREZ', 'AZARIAS')


def test_enlaza_londono(datos):
    ps, al, wy = datos
    t = construir(ps, al, wy, manual={})
    r = t.iloc[0]
    sid = al[al.apellido == 'LONDONO'].jugador_id.item()
    assert (r.jugador_wyscout, r.sics_id, r.metodo) == ('A. Londoño', sid, 'auto')
    assert r.partidos_compartidos == 1


def test_impedir_y_forzar(datos):
    ps, al, wy = datos
    sid = int(al[al.apellido == 'LONDONO'].jugador_id.item())
    t = construir(ps, al, wy, manual={'impedir': [{'wyscout': 'A. Londoño', 'sics_id': sid}]})
    assert t.iloc[0].metodo == 'sin_enlace'
    t = construir(ps, al, wy, manual={'forzar': [{'wyscout': 'A. Londoño', 'sics_id': 1, 'nota': 'x'}]})
    assert (t.iloc[0].sics_id, t.iloc[0].metodo) == (1, 'manual')


def test_conflicto_con_homonimo(datos):
    ps, al, wy = datos
    dup = al[al.apellido == 'LONDONO'].assign(jugador_id=999999)
    t = construir(ps, pd.concat([al, dup]), wy, manual={})
    assert t.iloc[0].metodo == 'conflicto'
    assert pd.isna(t.iloc[0].sics_id)


def test_edad_descarta_y_resuelve_homonimos():
    """Con la edad del export de liga y el año de nacimiento de SICS, un candidato de
    otra edad no se enlaza, y dos homónimos de edad distinta dejan de ser conflicto
    (2026-12-05)."""
    sics = pd.DataFrame({
        'jugador_id': ["VALLE GONZALO ('96)", "PEREZ JUAN ('90)", "PEREZ JUAN ('04)"],
        'jugador': ['VALLE GONZALO', 'PEREZ JUAN', 'PEREZ JUAN'],
        'equipo': ['LDU QUITO', 'AUCAS', 'AUCAS'],
        'temporada': ['2026'] * 3,
        'anio_nacimiento': [1996, 1990, 2004]})
    extra = pd.DataFrame({
        'jugador_id': ['liga:LDU Quito/G. Valle', 'liga:Aucas/J. Pérez'],
        'jugador_wyscout': ['G. Valle', 'J. Pérez'],
        'temporada': ['2026', '2026'], 'equipo': ['LDU Quito', 'Aucas'],
        'edad': [20, 22]})              # Valle con 20 años no es el del 96; Pérez es el del 04
    vacio = pd.DataFrame(columns=['jugador_id', 'jugador_wyscout', 'temporada', 'fecha'])
    from uc_scout import maestra
    m = maestra.construir_por_temporada(sics, vacio, manual={}, extra=extra).set_index('jugador_wyscout')
    assert m.loc['liga:LDU Quito/G. Valle', 'metodo'] == 'sin_enlace'
    assert 'edad distinta' in m.loc['liga:LDU Quito/G. Valle', 'evidencia']
    assert m.loc['liga:Aucas/J. Pérez', 'metodo'] == 'auto'
    assert m.loc['liga:Aucas/J. Pérez', 'sics_id'] == "PEREZ JUAN ('04)"


def test_apellido_y_edad_con_otra_inicial():
    """SICS y Wyscout usan otro nombre de pila: se enlaza por equipo + apellido + edad
    solo si es el único candidato y nadie más tiene ya a ese jugador de SICS."""
    from uc_scout import maestra
    sics = pd.DataFrame({
        'jugador_id': ["BOLANOS DENILSON ('00)", "LEON FERNANDO ('93)", "LEON FERNANDO2 ('93)"],
        'jugador': ['BOLANOS DENILSON', 'LEON FERNANDO', 'LEON PABLO'],
        'equipo': ['CSD MACARA', 'EMELEC', 'EMELEC'],
        'temporada': ['2026'] * 3, 'anio_nacimiento': [2000, 1993, 1993]})
    extra = pd.DataFrame({
        'jugador_id': ['liga:Macará/J. Bolaños', 'liga:Emelec/L. León'],
        'jugador_wyscout': ['J. Bolaños', 'L. León'],
        'temporada': ['2026'] * 2, 'equipo': ['Macará', 'Emelec'], 'edad': [26, 33]})
    vacio = pd.DataFrame(columns=['jugador_id', 'jugador_wyscout', 'temporada', 'fecha'])
    m = maestra.construir_por_temporada(sics, vacio, manual={}, extra=extra).set_index('jugador_wyscout')
    assert m.loc['liga:Macará/J. Bolaños', 'sics_id'] == "BOLANOS DENILSON ('00)"
    assert m.loc['liga:Emelec/L. León', 'metodo'] == 'sin_enlace'      # dos León de esa edad: no se adivina
