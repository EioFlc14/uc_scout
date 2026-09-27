"""Parser del JSON de eventing de SICS → tablas largas (§4.1, §7.2 punto 10).

Salidas, una fila por:
  · evento      → `eventos`      (todos, incluidos espejos y fases de equipo)
  · jugador     → `alineaciones` (acta: titulares y suplentes de ambos equipos)
  · partido     → `partido`      (dict de metadatos)

Reglas de §4.1 que aplica el parser:
  · nombres de evento y tag con espacios normalizados ("Duel \\nLost" → "Duel Lost");
  · coordenadas numéricas desde `*PointNorm` (normalizadas a la dirección de
    ataque del equipo del evento); las crudas se conservan con sufijo `_raw`;
  · tiempo continuo desde el inicio del partido, porque el minuto del archivo
    reinicia en cada período;
  · los espejos NO se borran: se marcan con `es_espejo`. Un evento "X Against"
    lleva el equipo que defiende (y en `Shot Against`, su arquero), así que sirve
    para métricas del defensor. Para contar acciones propias hay que filtrar
    `es_espejo == False` y el tipo de evento propio.

Lo que el parser no hace: calcular métricas, minutos jugados ni asignar puesto.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from uc_scout.ingest.base import obtener
from uc_scout.rutas import INTERIM


def _norm(s: str | None) -> str | None:
    return ' '.join(s.split()) if s is not None else None


def _punto(s: str | None) -> tuple[float | None, ...]:
    """'x;y' o 'x;y;z' → floats. None si falta."""
    if not s:
        return (None, None, None)
    v = [float(c) for c in s.split(';')]
    return tuple(v + [None] * (3 - len(v)))


def _seg(minuto: int, segundo: int) -> int:
    return minuto * 60 + segundo


@dataclass
class PartidoSICS:
    partido: dict
    alineaciones: pd.DataFrame
    eventos: pd.DataFrame


def parsear(crudo: dict) -> PartidoSICS:
    md = crudo['matchData']
    partido_id = md['id']

    partido = {
        'partido_id': partido_id,
        'fecha': md['date'],
        'jornada': md.get('matchday'),
        'temporada_id': md['season']['id'],
        'temporada': md['season']['name'],
        'competicion_id': md['competition']['id'],
        'competicion': md['competition']['name'],
        'local_id': md['homeTeam']['id'],
        'local': md['homeTeam']['name'],
        'visitante_id': md['awayTeam']['id'],
        'visitante': md['awayTeam']['name'],
        'modulo_local': md.get('homeModule'),
        'modulo_visitante': md.get('awayModule'),
        'ultima_edicion': md.get('lastEdit'),
    }

    filas = []
    for lado, clave, modulo in (('local', 'homeTeam', 'homeModule'),
                                ('visitante', 'awayTeam', 'awayModule')):
        eq = md[clave]
        for p in eq['player']:
            filas.append({
                'partido_id': partido_id,
                'equipo_id': eq['id'],
                'equipo': eq['name'],
                'lado': lado,
                'modulo': md.get(modulo),
                'jugador_id': p['id'],
                'nombre': p['firstName'],
                'apellido': p['lastName'],
                'dorsal': p.get('shirtNumber'),
                'posicion': p.get('position'),
                'estado': p.get('status'),
                'module_position': p.get('module_position'),
            })
    alineaciones = pd.DataFrame(filas)

    # Duración de cada período = el final del último evento registrado en él.
    # Es una aproximación: el JSON no trae el pitido final de cada período.
    eventos_raw = crudo['event']
    duracion: dict[int, int] = {}
    for e in eventos_raw:
        pid = e['period']['id']
        duracion[pid] = max(duracion.get(pid, 0), _seg(e['endMinute'], e['endSecond']))
    offset, acum = {}, 0
    for pid in sorted(duracion):
        offset[pid] = acum
        acum += duracion[pid]

    filas = []
    for orden, e in enumerate(eventos_raw):
        evento = _norm(e['event']['description'])
        pf = e.get('playerFrom') or []
        if len(pf) > 1:
            raise ValueError(f'{e["idEvent"]}: playerFrom con {len(pf)} jugadores, no previsto')
        jug = pf[0] if pf else None
        rec = e.get('playerTo')
        pid = e['period']['id']
        t_ini = _seg(e['startMinute'], e['startSecond'])
        t_fin = _seg(e['endMinute'], e['endSecond'])
        xi, yi, _ = _punto(e.get('startPointNorm'))
        xf, yf, _ = _punto(e.get('endPointNorm'))
        xi_r, yi_r, _ = _punto(e.get('startPoint'))
        xf_r, yf_r, _ = _punto(e.get('endPoint'))
        xs, ys, zs = _punto(e.get('intersectionPointNorm'))
        filas.append({
            'partido_id': partido_id,
            'orden': orden,
            'id_evento': e['idEvent'],
            'id_grupo': e['idGroup'],
            'evento_id': e['event']['id'],
            'evento': evento,
            'es_espejo': evento.endswith(' Against'),
            'tags': [_norm(t['description']) for t in e['tag']],
            'tag_ids': [t['id'] for t in e['tag']],
            'resultado': e.get('result'),
            'equipo_id': e['team']['id'],
            'equipo': e['team']['name'],
            'jugador_id': jug['id'] if jug else None,
            'jugador': f'{jug["lastName"]} {jug["firstName"]}' if jug else None,
            'receptor_id': rec['id'] if rec else None,
            'receptor': f'{rec["lastName"]} {rec["firstName"]}' if rec else None,
            'periodo': pid,
            'min_ini': e['startMinute'], 'seg_ini': e['startSecond'],
            'min_fin': e['endMinute'], 'seg_fin': e['endSecond'],
            't_ini_s': offset[pid] + t_ini,
            't_fin_s': offset[pid] + t_fin,
            'x_ini': xi, 'y_ini': yi, 'x_fin': xf, 'y_fin': yf,
            'x_ini_raw': xi_r, 'y_ini_raw': yi_r, 'x_fin_raw': xf_r, 'y_fin_raw': yf_r,
            'x_linea_gol': xs, 'y_linea_gol': ys, 'z_linea_gol': zs,
        })
    eventos = pd.DataFrame(filas)
    for c in ('jugador_id', 'receptor_id'):
        eventos[c] = eventos[c].astype('Int64')

    partido['duracion_periodos_s'] = duracion
    return PartidoSICS(partido, alineaciones, eventos)


def guardar(p: PartidoSICS, carpeta: Path = INTERIM / 'sics') -> list[Path]:
    """Escribe eventos y alineaciones en Parquet, un par de archivos por partido."""
    carpeta.mkdir(parents=True, exist_ok=True)
    pid = p.partido['partido_id']
    rutas = [carpeta / f'{pid}_eventos.parquet', carpeta / f'{pid}_alineaciones.parquet']
    p.eventos.assign(**{k: v for k, v in p.partido.items() if k in ('fecha', 'competicion', 'temporada')}) \
        .to_parquet(rutas[0], index=False)
    p.alineaciones.to_parquet(rutas[1], index=False)
    return rutas


if __name__ == '__main__':
    # python -m uc_scout.ingest.sics_json <ruta_o_nombre.json> [...]
    for ref in sys.argv[1:]:
        p = parsear(obtener('sics', ref))
        for r in guardar(p):
            print(r)
