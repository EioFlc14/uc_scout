"""Recetas JSON → columnas del CSV de SICS, con su estado verificado.

Salida: config/recetas_sics_json.yaml

Por qué existe (§4.2): el JSON es la fuente primaria de los conteos, porque trae a
todos los jugadores de los dos equipos; el CSV viene incompleto (12 de 16). Pero
el mapeo criterio → métricas (§4.8) nombra columnas del CSV. Cada receta dice qué
eventos del JSON reproducen una columna, y este generador lo COMPRUEBA contra
todos los pares (JSON, CSV) del mismo partido que haya en data/:

  verificada  reproduce la columna exacta en todos los jugadores del CSV y hay al
              menos MIN_JUGADORES jugadores con valor > 0 → el pipeline usa el JSON
  coherente   reproduce exacto, pero con menos evidencia → se sigue usando el CSV
  fallida     no reproduce → se usa el CSV, y la receta hay que revisarla

Las recetas se escriben aquí, a mano y con criterio semántico (el nombre de la
columna y el tag tienen que corresponder), no por búsqueda ciega: con un partido,
muchas columnas casi vacías "coinciden" con recetas absurdas. Descargar más
partidos y volver a correr esto es lo que promueve recetas a `verificada`.

Uso: uv run python analysis/gen_recetas.py
"""
import datetime
import sys

import pandas as pd
import yaml

from uc_scout.ingest import obtener
from uc_scout.ingest.sics_csv import parsear as parsear_csv
from uc_scout.ingest.sics_json import parsear as parsear_json
from uc_scout.metrics.recetas import ZONAS, aplicar
from uc_scout.rutas import CONFIG, DATA

MIN_JUGADORES = 3

# Pares (JSON, CSV) del mismo partido disponibles hoy. Añadir aquí los nuevos.
PARES = [
    (DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json', DATA / 'SICS.tv-players J24.csv'),
]

# columna del CSV → receta. Campos: evento (uno o lista), tags (todos requeridos), sin_tags,
# resultado (POS/NEG), rol (jugador | receptor), zona (de ZONAS), espejo (solo "… Against").
R = {
    'Passes':                        {'evento': 'Pass'},
    'Accurate Passes':               {'evento': 'Pass', 'tags': ['Accurate']},
    'Passes Received':               {'evento': 'Pass', 'tags': ['Accurate'], 'rol': 'receptor'},
    'Passes in the Box':             {'evento': 'Pass', 'tags': ['To Penalty Area']},
    'Accurate Passes in the Box':    {'evento': 'Pass', 'tags': ['Accurate', 'To Penalty Area']},
    'Passes Received in the Box':    {'evento': 'Pass', 'tags': ['Accurate', 'To Penalty Area'], 'rol': 'receptor'},
    'Killer Passes':                 {'evento': 'Killer Pass'},
    'Killer Passes Received':        {'evento': 'Killer Pass', 'rol': 'receptor'},
    'Killer Passes in the Box':      {'evento': 'Killer Pass', 'zona': 'fin_en_area_rival'},
    'Killer Passes Received in the Box': {'evento': 'Killer Pass', 'rol': 'receptor', 'zona': 'fin_en_area_rival'},
    'Third Passes':                  {'evento': 'Killer Pass', 'tags': ['Third Pass']},
    'Assists':                       {'evento': 'Assist'},
    'Goal Assists':                  {'evento': 'Assist', 'tags': ['With Goal']},
    'Assists in the Box':            {'evento': 'Assist', 'zona': 'fin_en_area_rival'},
    'Crosses':                       {'evento': 'Side Balls', 'tags': ['Cross']},
    'Accurate Crosses':              {'evento': 'Side Balls', 'tags': ['Accurate', 'Cross']},
    'Early Cross':                   {'evento': 'Side Balls', 'tags': ['Early Cross']},
    'Accurate early crosses':        {'evento': 'Side Balls', 'tags': ['Accurate', 'Early Cross']},
    'Late crosses':                  {'evento': 'Side Balls', 'tags': ['Late Cross']},
    'Accurate late crosses':         {'evento': 'Side Balls', 'tags': ['Accurate', 'Late Cross']},
    'Cut Back':                      {'evento': 'Side Balls', 'tags': ['Cut Back']},
    'Accurate Cut Back':             {'evento': 'Side Balls', 'tags': ['Accurate', 'Cut Back']},
    'Shots':                         {'evento': 'Shot'},
    'Shots on Target':               {'evento': 'Shot', 'tags': ['On Target']},
    'Shots from Inside the Box':     {'evento': 'Shot', 'tags': ['From inside the Penalty Area']},
    'Shots from Outside the Box':    {'evento': 'Shot', 'tags': ['From outside the Penalty Area']},
    'Shots on Target from Inside the Box':  {'evento': 'Shot', 'tags': ['From inside the Penalty Area', 'On Target']},
    'Shots on Target from Outside the Box': {'evento': 'Shot', 'tags': ['From outside the Penalty Area', 'On Target']},
    'Head Shot':                     {'evento': 'Shot', 'tags': ['Headed Shot']},
    'Goals':                         {'evento': 'Goal'},
    'Dribbling':                     {'evento': 'Dribbling'},
    'Successful Dribbling':          {'evento': 'Dribbling', 'resultado': 'POS'},
    'Suffered Dribbling':            {'evento': 'Dribbling Suffered'},
    'Negative Suffered Dribbling':   {'evento': 'Dribbling Suffered', 'resultado': 'NEG'},
    'Duels':                         {'evento': ['Duel Won', 'Duel Lost']},
    'Duels Won':                     {'evento': 'Duel Won'},
    'Defensive Duels':               {'evento': ['Duel Won', 'Duel Lost'], 'tags': ['Defensive']},
    'Defensive Duels Won':           {'evento': 'Duel Won', 'tags': ['Defensive']},
    'Defensive Duels Lost':          {'evento': 'Duel Lost', 'tags': ['Defensive']},
    'Offensive Duels':               {'evento': ['Duel Won', 'Duel Lost'], 'tags': ['Offensive']},
    'Offensive Duels Won':           {'evento': 'Duel Won', 'tags': ['Offensive']},
    'Offensive Duels Lost':          {'evento': 'Duel Lost', 'tags': ['Offensive']},
    'Aerial Duels':                  {'evento': ['Duel Won', 'Duel Lost'], 'tags': ['Aerial']},
    'Aerial Duels Won':              {'evento': 'Duel Won', 'tags': ['Aerial']},
    'Tackles':                       {'evento': ['Duel Won', 'Duel Lost'], 'tags': ['Tackle']},
    'Tackles Won':                   {'evento': 'Duel Won', 'tags': ['Tackle']},
    'Ball Recoveries':               {'evento': 'Ball Recovery'},
    'Ball Recoveries in Offensive Half': {'evento': 'Ball Recovery', 'zona': 'inicio_campo_rival'},
    'Lost Possessions':              {'evento': 'Possession Lost'},
    'Lost Possessions in Defensive Half': {'evento': 'Possession Lost', 'zona': 'inicio_campo_propio'},
    'Set Pieces: Corner':            {'evento': 'Set Pieces', 'tags': ['Corner']},
    'Set Pieces: Central Free Kick': {'evento': 'Set Pieces', 'tags': ['Central Free Kick']},
    'Set Pieces: Lateral Free Kick': {'evento': 'Set Pieces', 'tags': ['Lateral Free Kick']},
    'Fouls':                         {'evento': 'Foul'},
    'Fouls Suffered':                {'evento': 'Foul Suffered'},
    'Offsides':                      {'evento': 'Offside'},
    'Yellow Cards':                  {'evento': 'Yellow Card'},
    'Goalkeeper Plays Received':     {'evento': 'GK Play', 'rol': 'receptor'},
    'Goalkeeper Passes':             {'evento': 'GK Play', 'tags': ['Pass']},
    'Foot Kicks':                    {'evento': 'GK Play', 'tags': ['Foot Kick']},
    'Throws':                        {'evento': 'GK Play', 'tags': ['Throw']},
    'Saves':                         {'evento': 'GK Save'},
    'Hand Saves':                    {'evento': 'GK Save', 'tags': ['Hand']},
    'Throwns by Hand':               {'evento': 'GK Play', 'tags': ['Thrown by hand']},
    'Claims':                        {'evento': 'GK Claim'},
    # `Shot Against` lleva como jugador al arquero que enfrenta el tiro (§4.1), salvo
    # si el tiro se bloquea: entonces va el defensor que lo bloquea
    'Shots on Target Suffered':      {'evento': 'Shot Against', 'tags': ['On Target'],
                                      'sin_tags': ['Blocked'], 'espejo': True},
    'Shots on Target Saved':         {'evento': 'Shot Against', 'tags': ['On Target', 'GK Save'], 'espejo': True},
    'Goals Suffered by Goalkeeper':  {'evento': 'Goal Suffered'},
    'Duels Won on Foul':             {'evento': 'Duel Won', 'tags': ['Without Goal Foul']},
    'Head Goals':                    {'evento': 'Shot', 'tags': ['Headed Shot', 'Goal']},
    'Shots Goal from Inside The Box':  {'evento': 'Shot', 'tags': ['From inside the Penalty Area', 'Goal']},
    'Shots Goal from Outside The Box': {'evento': 'Shot', 'tags': ['From outside the Penalty Area', 'Goal']},
}

# Columnas sin receta por ahora, y por qué. El pipeline las toma del CSV.
SIN_RECETA = {
    'Touches': 'ninguna combinación de hasta 4 tipos de evento las reproduce',
    'Touches in the defensive half': 'ídem Touches',
    'Touches in the offensive half': 'ídem Touches',
    'Touches in the offensive third': 'ídem Touches',
    'Touches in opposite box': 'la única combinación que coincide falla en las demás zonas: casualidad',
    'Touches in assist zone': 'zona no definida en lo que tenemos',
    'One-Two': 'ni como autor ni como receptor del evento One-Two coincide',
    'Goals Provoked': 'definición desconocida; 0 en la muestra',
    'Goals on Penalty': 'no se ha identificado el tag de penalti en un gol; 0 en la muestra',
    'Successful Goalkeeper Passes': 'en la muestra coincide con Goalkeeper Passes: no se sabe qué distingue el éxito',
    'Successful Throws': 'ningún tag distingue el saque exitoso (Lara: 3 Throws, 2 Successful)',
    'Foot Saves': 'ningún tag de pie en GK Save en la muestra (solo Hand y Body); 0 en el CSV',
    'Goalkeeper touches outside the penalty box': 'depende del puesto: el CSV da 0 a los jugadores de campo',
    'Shots from the Goal area': 'zona del área chica sin verificar; 0 en la muestra',
    'Set Pieces Conceded: Corner': 'los `Set Pieces Against` no llevan jugador; 0 en la muestra para todos',
    'Set Pieces Conceded: Central Free Kick': 'ídem Set Pieces Conceded: Corner',
    'Set Pieces Conceded: Lateral Free Kick': 'ídem Set Pieces Conceded: Corner',
    'Goals on Open Play started from Corner': 'exige reconstruir la secuencia; 0 en la muestra',
    'Goals on Open Play started from Lateral FreeKick': 'ídem; 0 en la muestra',
    'Decisive Actions Positive': 'definición desconocida; 0 en la muestra',
    'Decisive Actions Negative': 'definición desconocida; 0 en la muestra',
}


def main():
    filas = {c: {'exacta': True, 'jugadores_con_valor': 0, 'partidos': 0} for c in R}
    for js, cs in PARES:
        ev = parsear_json(obtener('sics', str(js))).eventos
        csv = parsear_csv(obtener('sics_csv', str(cs))).set_index('jugador')
        calc = aplicar(ev, R)                       # índice: jugador (nombre SICS)
        for c in R:
            y = csv[c].astype(int)
            x = calc[c].reindex(y.index).fillna(0).astype(int)
            f = filas[c]
            f['exacta'] &= bool((x == y).all())
            f['jugadores_con_valor'] += int((y > 0).sum())
            f['partidos'] += 1
            if not (x == y).all():
                f.setdefault('diferencias', {}).update(
                    {j: [int(a), int(b)] for j, a, b in zip(y.index, x, y) if a != b})

    recetas = {}
    for c, rec in R.items():
        f = filas[c]
        estado = ('fallida' if not f['exacta'] else
                  'verificada' if f['jugadores_con_valor'] >= MIN_JUGADORES else 'coherente')
        recetas[c] = {**rec, 'estado': estado,
                      'evidencia': f'{f["partidos"]} partido(s), {f["jugadores_con_valor"]} '
                                   f'jugador(es) con valor > 0'}
        if 'diferencias' in f:
            recetas[c]['diferencias_json_csv'] = f['diferencias']

    cuenta = pd.Series([r['estado'] for r in recetas.values()]).value_counts().to_dict()
    cab = (f'# RECETAS JSON → COLUMNAS DEL CSV DE SICS\n'
           f'# Generado por analysis/gen_recetas.py el {datetime.date.today()}. No editar a mano:\n'
           f'# las recetas se escriben en el generador y el estado lo calcula él.\n#\n'
           f'# El pipeline usa el JSON solo si estado = verificada; si no, la columna sale del CSV.\n'
           f'# verificada = exacta en todos los jugadores y >= {MIN_JUGADORES} con valor > 0.\n')
    datos = {'version': str(datetime.date.today()), 'min_jugadores': MIN_JUGADORES,
             'pares_verificados': [f'{j.name} ↔ {c.name}' for j, c in PARES],
             'resumen': cuenta, 'zonas': ZONAS, 'recetas': recetas, 'sin_receta': SIN_RECETA}
    with open(CONFIG / 'recetas_sics_json.yaml', 'w', encoding='utf-8') as f:
        f.write(cab + '\n' + yaml.safe_dump(datos, allow_unicode=True, sort_keys=False, width=100))
    print(f'config/recetas_sics_json.yaml · {cuenta} · {len(SIN_RECETA)} sin receta')
    if cuenta.get('fallida'):
        print('RECETAS FALLIDAS:', [c for c, r in recetas.items() if r['estado'] == 'fallida'])
        sys.exit(1)


if __name__ == '__main__':
    main()
