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
