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
"""
import unicodedata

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


def mismo_equipo(a: str, b: str) -> bool:
    ta = set(plegar(a).split()) - _RUIDO_EQUIPO
    tb = set(plegar(b).split()) - _RUIDO_EQUIPO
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
    wyscout:       jugador_wyscout, fecha, local, visitante (de wyscout_xlsx)
    """
    manual = _manual() if manual is None else manual
    impedir = {(i['wyscout'], i['sics_id']) for i in manual.get('impedir') or []}
    forzar = {i['wyscout']: i for i in manual.get('forzar') or []}

    ps = partidos_sics.assign(dia=pd.to_datetime(partidos_sics.fecha).dt.date)
    filas = []
    for wy_nombre, g in wyscout.groupby('jugador_wyscout'):
        if wy_nombre in forzar:
            f = forzar[wy_nombre]
            filas.append({'jugador_wyscout': wy_nombre, 'sics_id': f['sics_id'],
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
                    if (wy_nombre, j.jugador_id) in impedir:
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
        filas.append({'jugador_wyscout': wy_nombre, 'sics_id': sid, 'metodo': metodo,
                      'partidos_compartidos': compartidos, 'evidencia': evid})

    t = pd.DataFrame(filas, columns=['jugador_wyscout', 'sics_id', 'metodo',
                                     'partidos_compartidos', 'evidencia'])
    t['sics_id'] = t.sics_id.astype('Int64')
    t['transfermarkt_id'] = pd.NA          # §5.14: scraping propio, más adelante
    return t
