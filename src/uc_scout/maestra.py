"""Tabla maestra de jugadores: SICS id ↔ nombre Wyscout (↔ Transfermarkt, después).

Regla de enlace (§5.21), porque el export de Wyscout no trae id ni nombre dentro
(§4.4): un nombre de Wyscout se enlaza con un jugador de SICS cuando aparecen en
el MISMO PARTIDO (misma fecha y mismos equipos) y el nombre coincide por
apellido sin tildes + inicial del nombre.

  · Wyscout no dice en qué equipo jugaba: se buscan candidatos en los dos.
  · Si en todos los partidos compartidos sale el mismo id de SICS → enlace `auto`.
  · Si salen varios ids distintos → `conflicto`, no se enlaza: lo resuelve
    config/maestra_manual.yaml.
  · Las correcciones manuales mandan sobre la regla.

Con el CSV de TEMPORADA de SICS no hay partidos que compartir: el enlace es por
misma temporada + mismo equipo + nombre compatible (`construir_por_temporada`).
El equipo del jugador en Wyscout se deduce de sus partidos (wyscout_xlsx).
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


def mismo_jugador(wyscout: str, apellido: str, nombre: str) -> bool:
    """"A. Londoño" ↔ apellido LONDONO, nombre AZARIAS.

    El apellido de Wyscout tiene que ser el comienzo del apellido de SICS
    ("J. Mina" ↔ "MINA JARA"); la inicial, si la hay, la del primer nombre.
    """
    w = plegar(wyscout).split()
    inicial = w[0][0] if w and w[0].endswith('.') else None
    ape_w = [t for t in w if not t.endswith('.')]
    ape_s = plegar(apellido).split()
    nom_s = plegar(nombre).split()
    if not ape_w or ape_s[:len(ape_w)] != ape_w:
        return False
    return inicial is None or (bool(nom_s) and nom_s[0][0] == inicial)


def _manual() -> dict:
    with open(CONFIG / 'maestra_manual.yaml', encoding='utf-8') as f:
        return yaml.safe_load(f)


def construir(partidos_sics: pd.DataFrame, alineaciones: pd.DataFrame,
              wyscout: pd.DataFrame, manual: dict | None = None) -> pd.DataFrame:
    """
    partidos_sics: partido_id, fecha, local, visitante (uno por partido parseado)
    alineaciones:  partido_id, jugador_id, apellido, nombre (de sics_json)
    wyscout:       jugador_wyscout, fecha, local, visitante (de wyscout_xlsx), y
                   jugador_id si lo hay: la clave cuando dos archivos comparten nombre.
                   La columna `jugador_wyscout` de la salida es esa clave.
    """
    manual = _manual() if manual is None else manual
    impedir = {(i['wyscout'], i['sics_id']) for i in manual.get('impedir') or []}
    # aquí los ids de SICS son los numéricos del JSON; las claves de CSV de temporada
    # ("NOMBRE ('99)") son de construir_por_temporada
    forzar = {i['wyscout']: i for i in manual.get('forzar') or [] if str(i['sics_id']).isdigit()}

    ps = partidos_sics.assign(dia=pd.to_datetime(partidos_sics.fecha).dt.date)
    filas = []
    clave = 'jugador_id' if 'jugador_id' in wyscout else 'jugador_wyscout'
    for wy_id, g in wyscout.groupby(clave):
        wy_nombre = g.jugador_wyscout.iloc[0]
        if wy_id in forzar or wy_nombre in forzar:
            f = forzar.get(wy_id) or forzar[wy_nombre]
            filas.append({'jugador_wyscout': wy_id, 'sics_id': f['sics_id'],
                          'metodo': 'manual', 'partidos_compartidos': None,
                          'evidencia': f.get('nota')})
            continue
        votos: dict[int, list[int]] = {}
        compartidos = 0
        for _, r in g.iterrows():
            dia = pd.Timestamp(r.fecha).date()
            cand = ps[(ps.dia == dia)
                      & ps.apply(lambda p: mismo_equipo(p.local, r.local)
                                 and mismo_equipo(p.visitante, r.visitante), axis=1)]
            for pid in cand.partido_id:
                compartidos += 1
                al = alineaciones[alineaciones.partido_id == pid]
                for _, j in al.iterrows():
                    if {(wy_id, j.jugador_id), (wy_nombre, j.jugador_id)} & impedir:
                        continue
                    if mismo_jugador(wy_nombre, j.apellido, j.nombre):
                        votos.setdefault(int(j.jugador_id), []).append(int(pid))
        if len(votos) == 1:
            (sid, pids), = votos.items()
            metodo, evid = 'auto', f'partidos {sorted(set(pids))}'
        elif votos:
            sid, metodo, evid = None, 'conflicto', f'candidatos {sorted(votos)}'
        else:
            sid = None
            metodo = 'sin_enlace'
            evid = 'ningún partido en común con SICS' if not compartidos else 'ningún nombre compatible'
        filas.append({'jugador_wyscout': wy_id, 'sics_id': sid, 'metodo': metodo,
                      'partidos_compartidos': compartidos, 'evidencia': evid})

    t = pd.DataFrame(filas, columns=['jugador_wyscout', 'sics_id', 'metodo',
                                     'partidos_compartidos', 'evidencia'])
    t['sics_id'] = t.sics_id.astype('Int64')
    t['transfermarkt_id'] = pd.NA          # §5.14: scraping propio, más adelante
    return t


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


def equipos_wyscout(wy: pd.DataFrame) -> pd.DataFrame:
    """jugador_id × temporada × equipo: ver construir_por_temporada."""
    import re
    largo = pd.concat([wy[['jugador_id', 'temporada', 'local']].rename(columns={'local': 'equipo'}),
                       wy[['jugador_id', 'temporada', 'visitante']].rename(columns={'visitante': 'equipo'})])
    n = wy.groupby(['jugador_id', 'temporada']).size().rename('partidos')
    c = largo.groupby(['jugador_id', 'temporada', 'equipo']).size().rename('n').reset_index().join(
        n, on=['jugador_id', 'temporada'])
    c = c[(c.n >= 3) & (c.n >= c.partidos / 4)][['jugador_id', 'temporada', 'equipo']]
    if 'carpeta' in wy:
        ult = wy.groupby('jugador_id').temporada.max()
        carp = wy.drop_duplicates('jugador_id').set_index('jugador_id').carpeta.dropna()
        carp = carp[carp != '']
        extra = pd.DataFrame({'jugador_id': carp.index, 'temporada': ult.reindex(carp.index).to_numpy(),
                              'equipo': [re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', c.split('/')[-1]) for c in carp]})
        c = pd.concat([c, extra])
    return c.drop_duplicates().reset_index(drop=True)


def construir_por_temporada(sics: pd.DataFrame, wyscout: pd.DataFrame,
                            manual: dict | None = None, extra: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    sics:     filas de los CSV de temporada (jugador_id, jugador, equipo, temporada),
              también las `sin_minutos`: dicen por qué equipos pasó un traspasado
    wyscout:  tabla de wyscout_xlsx (jugador_id, jugador_wyscout, carpeta, fecha,
              local, visitante, temporada…)

    Equipos de un jugador de Wyscout en una temporada: los que aparecen en al menos
    3 de sus partidos y en una cuarta parte de ellos (los rivales cambian, su equipo
    no), más la carpeta de descarga en su temporada más reciente — se descarga por
    plantel actual, y "UniversidadCatolica" se lee "Universidad Catolica".
    La temporada de SICS puede llevar sufijo ("2026-Apertura"): cuenta el año.

    `extra`: jugadores del export de liga entera de Wyscout (jugador_id,
    jugador_wyscout, temporada, equipo y, si la hay, edad), que no traen partidos:
    su equipo y su temporada vienen dados.

    Edad (2026-12-05): si el export de liga trae la edad y SICS el año de
    nacimiento, un candidato cuya edad no cuadre (más de un año de diferencia) se
    descarta. Verificado antes de añadirlo: el 98,9 % de los enlaces cuadraba, y de
    los 45 que no, casi todos eran errores (nombre y apellido cruzados, homónimos).
    """
    manual = _manual() if manual is None else manual
    impedir = {(i['wyscout'], str(i['sics_id'])) for i in manual.get('impedir') or []}
    forzar = {i['wyscout']: i for i in manual.get('forzar') or []}
    wy = wyscout if 'jugador_id' in wyscout else wyscout.assign(jugador_id=wyscout.jugador_wyscout)
    if len(wy) and 'temporada' not in wy:
        wy = wy.assign(temporada=wy.fecha.dt.year.astype(str))
    eq = equipos_wyscout(wy) if len(wy) else pd.DataFrame(columns=['jugador_id', 'temporada', 'equipo'])
    nombres = wy.drop_duplicates('jugador_id').set_index('jugador_id').jugador_wyscout if len(wy) \
        else pd.Series(dtype=str)
    if extra is not None and len(extra):
        eq = pd.concat([eq, extra[['jugador_id', 'temporada', 'equipo']].astype({'temporada': str})],
                       ignore_index=True)
        nombres = pd.concat([nombres, extra.drop_duplicates('jugador_id').set_index('jugador_id').jugador_wyscout])
    edades = (pd.to_numeric(extra.drop_duplicates('jugador_id').set_index('jugador_id').edad, errors='coerce')
              if extra is not None and 'edad' in extra else pd.Series(dtype=float))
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
    # del mismo export (por nombre, o un segundo por apellido): sería otra persona.
    if len(t):
        export = t.jugador_wyscout.astype(str).str.startswith('liga:')
        flojo = t.evidencia.fillna('').str.startswith('mismo equipo, apellido y edad')
        n = t[t.sics_id.notna()].groupby([t.sics_id, export]).size()
        dup = [n.get((sid, e), 0) > 1 for sid, e in zip(t.sics_id, export)]
        quitar = flojo & pd.Series(dup, index=t.index)
        t.loc[quitar, 'evidencia'] = 'apellido y edad compatibles, pero ese jugador de SICS ya está enlazado'
        t.loc[quitar, ['sics_id', 'metodo']] = [None, 'sin_enlace']
    t['transfermarkt_id'] = pd.NA
    return t


def combinar(partes: list[pd.DataFrame]) -> pd.DataFrame:
    """Una fila por jugador de Wyscout: manda la primera parte que lo enlaza
    (`auto` o `manual`); si ninguna, la primera que lo tenga."""
    t = pd.concat([p.assign(sics_id=p.sics_id.astype('string'), _orden=i) for i, p in enumerate(partes)],
                  ignore_index=True)
    t['_ok'] = t.metodo.isin(['auto', 'manual'])
    return t.sort_values(['_ok', '_orden'], ascending=[False, True]) \
        .drop_duplicates('jugador_wyscout').drop(columns=['_ok', '_orden']).reset_index(drop=True)
