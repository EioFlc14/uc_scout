"""Tabla maestra SICS ↔ Wyscout por temporada, equipo, nombre y edad (§4.6).

(Los tests del enlace por partido, desde el JSON de SICS, se retiraron con él el
2026-12-06; el enlace por temporada tiene además tests en test_sics_temporada.py.)
"""
import pandas as pd

from uc_scout.maestra import mismo_equipo


def test_reglas_de_equipo():
    assert mismo_equipo('LIBERTAD FC', 'Libertad')
    assert mismo_equipo('UNIVERSIDAD CATOLICA', 'Universidad Católica')
    assert not mismo_equipo('LIBERTAD FC', 'Universidad Católica')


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
    from uc_scout import maestra
    m = maestra.construir_por_temporada(sics, extra, manual={}).set_index('jugador_wyscout')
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
    m = maestra.construir_por_temporada(sics, extra, manual={}).set_index('jugador_wyscout')
    assert m.loc['liga:Macará/J. Bolaños', 'sics_id'] == "BOLANOS DENILSON ('00)"
    assert m.loc['liga:Emelec/L. León', 'metodo'] == 'sin_enlace'      # dos León de esa edad: no se adivina
