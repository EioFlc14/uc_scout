"""Tabla maestra de jugadores: clave de SICS ↔ jugador de Wyscout (§4.6, §5.21).

SICS y Wyscout no comparten id, y el CSV de temporada de SICS no trae id numérico.
El enlace es por misma temporada + mismo equipo + nombre
compatible (apellido sin tildes + inicial, o apellido + edad), en
`construir_por_temporada`. Un candidato con edad incompatible se descarta; varios
candidatos → `conflicto`, no se enlaza. Las correcciones de
config/maestra_manual.yaml mandan sobre la regla.

(El enlace por partido compartido, desde el JSON de SICS, y el del export de Wyscout
por jugador se retiraron el 2026-12-06: solo se usan el CSV de temporada de SICS y
el export de liga de Wyscout.)
"""
import unicodedata
from functools import lru_cache

import pandas as pd
import yaml

from uc_scout.rutas import CONFIG

# Palabras que no distinguen a un club y cambian entre proveedores
# ("LIBERTAD FC" en SICS, "Libertad" en Wyscout).
_RUIDO_EQUIPO = {'fc', 'sc', 'cd', 'club', 'cf', 'ac', 'deportivo', 'de'}


def plegar(s: str) -> str:
    """Minúsculas, sin tildes ni apóstrofos, espacios normalizados."""
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    return ' '.join(s.replace("'", '').replace('.', '. ').split())


@lru_cache(maxsize=None)
def _fichas_equipo(e: str) -> frozenset:
    return frozenset(plegar(e).split()) - _RUIDO_EQUIPO


def mismo_equipo(a: str, b: str) -> bool:
    ta, tb = _fichas_equipo(a), _fichas_equipo(b)
    return bool(ta) and bool(tb) and (ta <= tb or tb <= ta)


def _manual() -> dict:
    with open(CONFIG / 'maestra_manual.yaml', encoding='utf-8') as f:
        return yaml.safe_load(f)


def mismo_jugador_completo(wyscout: str, completo: str) -> bool:
    """"A. Londoño" ↔ "LONDONO AZARIAS", cuando SICS da el nombre entero en un campo.

    Con inicial: el apellido de Wyscout es el comienzo del de SICS y la inicial es
    la de alguna palabra posterior ("J. Mina" ↔ "MINA JARA JOSE"). Sin inicial
    ("José Fajardo"), todas las palabras de Wyscout están en el de SICS, en
    cualquier orden.
    """
    w = plegar(wyscout).split()
    s = plegar(completo).split()
    inicial = w[0][0] if w and w[0].endswith('.') else None
    ape = [t for t in w if not t.endswith('.')]
    if not ape:
        return False
    if inicial is None:
        return set(ape) <= set(s)
    if s[:len(ape)] == ape and any(t[0] == inicial for t in s[len(ape):]):
        return True
    # SICS a veces antepone un nombre: "JERLY WILA PERALTA JEFFERSON" ↔ "J. Wila Peralta"
    for i in range(1, len(s) - len(ape) + 1):
        if s[i:i + len(ape)] == ape:
            resto = s[:i] + s[i + len(ape):]
            return any(t[0] == inicial for t in resto)
    # Wyscout da dos apellidos y SICS uno: "A. Chére Ayoví" ↔ "CHERE ANTONY"
    return len(ape) > 1 and len(s) == 2 and s[0] == ape[0] and s[1][0] == inicial


def mismo_apellido(wyscout: str, completo: str) -> bool:
    """Solo el apellido, sin mirar la inicial: "J. Bolaños" ↔ "BOLANOS DENILSON".
    Sirve únicamente junto con la edad y el equipo (`construir_por_temporada`)."""
    ape = [t for t in plegar(wyscout).split() if not t.endswith('.')]
    s = plegar(completo).split()
    return bool(ape) and len(s) > len(ape[:1]) and (s[:len(ape)] == ape or s[0] == ape[0])


def construir_por_temporada(sics: pd.DataFrame, wyscout: pd.DataFrame,
                            manual: dict | None = None) -> pd.DataFrame:
    """
    sics:     filas de los CSV de temporada (jugador_id, jugador, equipo, temporada),
              también las `sin_minutos`: dicen por qué equipos pasó un traspasado
    wyscout:  jugadores del export de liga entera de Wyscout (jugador_id,
              jugador_wyscout, temporada, equipo y, si la hay, edad): su equipo y su
              temporada vienen dados.

    La temporada de SICS puede llevar sufijo ("2026-Apertura"): cuenta el año.

    Edad (2026-12-05): si el export de liga trae la edad y SICS el año de
    nacimiento, un candidato cuya edad no cuadre (más de un año de diferencia) se
    descarta. Verificado antes de añadirlo: el 98,9 % de los enlaces cuadraba, y de
    los 45 que no, casi todos eran errores (nombre y apellido cruzados, homónimos).
    """
    manual = _manual() if manual is None else manual
    impedir = {(i['wyscout'], str(i['sics_id'])) for i in manual.get('impedir') or []}
    forzar = {i['wyscout']: i for i in manual.get('forzar') or []}
    eq = wyscout[['jugador_id', 'temporada', 'equipo']].astype({'temporada': str}).drop_duplicates()
    unicos = wyscout.drop_duplicates('jugador_id').set_index('jugador_id')
    nombres = unicos.jugador_wyscout
    edades = pd.to_numeric(unicos.edad, errors='coerce') if 'edad' in unicos else pd.Series(dtype=float)
    con_anio = 'anio_nacimiento' in sics
    s = sics.drop_duplicates(['jugador_id', 'equipo', 'temporada']).assign(
        anio=sics.temporada.astype(str).str[:4])
    # por año, sus filas y sus equipos distintos: se compara cada equipo de Wyscout
    # con unos cientos de equipos, no con cada fila de SICS (con 27 ligas eran 45
    # millones de comparaciones y 15 minutos)
    por_anio = {a: (g, g.equipo.unique()) for a, g in s.groupby('anio')}
    vacio = s.iloc[:0]
    filas = []
    for wy_id, g in eq.groupby('jugador_id'):
        nombre = nombres[wy_id]
        if wy_id in forzar or nombre in forzar:
            f = forzar.get(wy_id) or forzar[nombre]
            filas.append({'jugador_wyscout': wy_id, 'sics_id': str(f['sics_id']), 'metodo': 'manual',
                          'evidencia': f.get('nota')})
            continue
        votos: dict[str, set] = {}
        solo_apellido: dict[str, set] = {}     # mismo apellido y edad, otra inicial
        comparables, por_edad = 0, set()
        edad = edades.get(wy_id, float('nan'))
        for r in g.itertuples():
            g_anio, equipos = por_anio.get(str(r.temporada), (vacio, []))
            cand = g_anio[g_anio.equipo.isin([e for e in equipos if mismo_equipo(e, r.equipo)])]
            comparables += bool(len(cand))
            for c in cand.itertuples():
                if {(wy_id, c.jugador_id), (nombre, c.jugador_id)} & impedir:
                    continue
                nac = c.anio_nacimiento if con_anio else float('nan')
                hay_edad = pd.notna(edad) and pd.notna(nac)
                cuadra = hay_edad and abs(int(str(r.temporada)[:4]) - nac - edad) <= 1
                if mismo_jugador_completo(nombre, c.jugador):
                    if hay_edad and not cuadra:
                        por_edad.add(c.jugador_id)        # mismo nombre, otra edad: no es él
                        continue
                    votos.setdefault(c.jugador_id, set()).add(f'{r.equipo} {r.temporada}')
                elif cuadra and mismo_apellido(nombre, c.jugador):
                    solo_apellido.setdefault(c.jugador_id, set()).add(f'{r.equipo} {r.temporada}')
        if len(votos) == 1:
            (sid, ev), = votos.items()
            metodo, evid = 'auto', 'mismo equipo y temporada: ' + ', '.join(sorted(ev))
        elif not votos and len(solo_apellido) == 1:
            # SICS y Wyscout usan otro nombre de pila ("BOLANOS DENILSON" ↔ "J. Bolaños"):
            # se enlaza solo si en su equipo hay UN jugador con ese apellido y esa edad
            (sid, ev), = solo_apellido.items()
            metodo, evid = 'auto', 'mismo equipo, apellido y edad (otra inicial): ' + ', '.join(sorted(ev))
        elif votos:
            sid, metodo, evid = None, 'conflicto', f'candidatos {sorted(votos)}'
        else:
            sid, metodo = None, 'sin_enlace'
            evid = ('ningún equipo y temporada en común con SICS' if not comparables else
                    f'nombre compatible pero edad distinta: {sorted(por_edad)}' if por_edad else
                    'ningún nombre compatible')
        filas.append({'jugador_wyscout': wy_id, 'sics_id': sid, 'metodo': metodo, 'evidencia': evid})
    t = pd.DataFrame(filas, columns=['jugador_wyscout', 'sics_id', 'metodo', 'evidencia'])
    # Un enlace por apellido y edad no vale si ese jugador de SICS ya tiene otro enlace
    # (por nombre, o un segundo por apellido): sería otra persona.
    if len(t):
        flojo = t.evidencia.fillna('').str.startswith('mismo equipo, apellido y edad')
        n = t[t.sics_id.notna()].sics_id.value_counts()
        quitar = flojo & t.sics_id.map(n).fillna(0).gt(1)
        t.loc[quitar, 'evidencia'] = 'apellido y edad compatibles, pero ese jugador de SICS ya está enlazado'
        t.loc[quitar, ['sics_id', 'metodo']] = [None, 'sin_enlace']
    return t
