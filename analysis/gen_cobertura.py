"""
Genera analysis/Cobertura_Wyscout_vs_SICS.xlsx

Qué cubre cada proveedor POR SEPARADO, criterio por criterio. Cada métrica que el
mapeo cita se verifica contra las columnas reales de los exports de muestra, no
contra el menú de la plataforma.

Correr desde la raíz del repo:  python3 analysis/gen_cobertura.py

CATÁLOGO: manda `data/260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx` (91 criterios,
8 puestos, 12 perfiles). Los pesos y perfiles no intervienen en la cobertura.
Decisión del club, 2026-08-30. Antes mandaba el PDF "INDICADORES POR PUESTO
ESPECÍFICO UC" (92 criterios); de esa etapa quedan los ids quemados y los
criterios con origen "propuesta" — ver RETIRADOS.
"""
import collections
import json
import re
import unicodedata

import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, 'analysis')

D = 'data/'
OUT = 'analysis/Cobertura_Wyscout_vs_SICS.xlsx'

# --- criterios del Excel que NO están en el PDF: se retiran del catálogo ---
# El id queda quemado, no se reutiliza.
RETIRADOS = {
    'WG_005': 'Extremo · "Desborde, regate, 1x1": el Excel fusionó aquí los dos criterios de '
              'desequilibrio del PDF. Se recuperan por separado en WG_013 y WG_014.',
    'SH_011': '2 altura · "Continuidad en el juego": no existe en el PDF (allí solo está '
              'SH_002 "Continuidad, está conectado").',
    'ST_010': 'Delantero · "Presencia defensiva" duplicada. Se consolida en ST_009: mismo '
              'nombre, 2 de 3 métricas idénticas y un objetivo que solo describía la '
              'duplicación del archivo fuente.',
    'WG_004': 'Extremo · "Juego al espacio, verticalidad": no aparece en '
              '260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx, el catálogo definitivo del club. '
              'Era uno de los criterios del puesto que SÍ tenían dato, así que su baja '
              'empeora la cobertura del extremo.',
}
CONSOLIDA_EN = {'ST_010': 'ST_009'}  # sus métricas se suman al criterio superviviente

from catalogo import CATALOGO  # noqa: E402

# --- criterios del PDF que el Excel no mapeaba: propuesta propia, a validar ---
NUEVOS = {
    'FB_016': dict(
        tipo='Ofensivo',
        objetivo='Valorar capacidad de superar al rival en carrera, ganando la espalda por velocidad.',
        wyscout=['Carreras en profundidad', 'Regates', 'Regates logrados'],
        sics=['xT en conducción', 'Drible', 'Drible exitoso'],
        json=['Ball Carry', 'Dribbling', 'coordenadas (distancia y dirección de la conducción)'],
        kpis='metros progresados conduciendo/90; conducciones progresivas/90; regates en carrera',
        cobertura='Parcial', fuente='Video',
        obs='Sin tracking ni GPS no hay velocidad: los datos solo dicen que progresó conduciendo, '
            'no a qué velocidad ni si superó al rival por pique. Proxy, no medición.'),
    'WG_013': dict(
        tipo='Ofensivo',
        objetivo='Valorar capacidad de superar al rival desde una recepción parada o con poco espacio.',
        wyscout=['Regates', 'Regates logrados', 'Duelos ofensivos'],
        sics=['Drible', 'Drible exitoso', 'Duelos Ofensivos Ganados'],
        json=['Dribbling', 'Duel Won/Lost Offensive', 'coordenadas de banda'],
        kpis='% regate exitoso; regates/90; duelos ofensivos ganados/90',
        cobertura='Excelente', fuente='Datos + Video',
        obs='Hereda el mapeo que el Excel había puesto en WG_005. La condición "estático" '
            'necesita validación temporal o vídeo.'),
    'WG_014': dict(
        tipo='Ofensivo',
        objetivo='Valorar capacidad de superar al rival en carrera, ganando la espalda por velocidad.',
        wyscout=['Carreras en profundidad', 'Regates', 'Regates logrados'],
        sics=['xT en conducción', 'Drible', 'Drible exitoso'],
        json=['Ball Carry', 'Dribbling', 'coordenadas (distancia y dirección de la conducción)'],
        kpis='metros progresados conduciendo/90; conducciones progresivas/90; regates en carrera',
        cobertura='Parcial', fuente='Video',
        obs='Mismo límite que FB_016: la velocidad no está en el eventing. Proxy, no medición.'),
}

# --- diccionarios de traducción: nombre citado en el mapeo -> columna real ---
# None = la métrica no existe en el export de esa fuente.
WY = {
    'Acciones logradas': 'Acciones totales / logradas (2ª col)',
    'Acciones totales': 'Acciones totales / logradas',
    'Acciones totales/logradas': 'Acciones totales / logradas',
    'Asistencias': 'Asistencias', 'Asistencias a tiro': 'Asistencias a tiro',
    'Carreras en profundidad': 'Carreras en profundidad',
    'Centros': 'Centros / precisos', 'Centros precisos': 'Centros / precisos (2ª col)',
    'Cesión al arquero': 'Cesión al arquero / logrados',
    'Despejes': 'Despejes', 'Despejes como contexto': 'Despejes',
    'Duelos': 'Duelos / ganados', 'Duelos aéreos': 'Duelos aéreos / ganados',
    'Duelos aéreos como contexto': 'Duelos aéreos / ganados',
    'Duelos aéreos ganados': 'Duelos aéreos / ganados (2ª col)',
    'Duelos defensivos': 'Duelos defensivos / ganados',
    'Duelos defensivos como contexto': 'Duelos defensivos / ganados',
    'Duelos defensivos en campo propio': None,
    'Duelos defensivos en campo propio como contexto': None,
    'Duelos defensivos en propia mitad': None,
    'Duelos defensivos ganados': 'Duelos defensivos / ganados (2ª col)',
    'Duelos ganados': 'Duelos / ganados (2ª col)',
    'Duelos ofensivos': 'Duelos ofensivos / ganados',
    'Duelos por balón perdido': 'Duelos por balón perdido / ganados',
    'Entradas': 'Entradas a ras de suelo / logradas',
    'Faltas': 'Faltas', 'Faltas recibidas': 'Faltas recibidas',
    'Fueras de juego': 'Fuera de juego', 'Goles': 'Goles',
    'Goles recibidos': 'Goles recibidos', 'Interceptaciones': 'Interceptaciones',
    'Interceptaciones y recuperaciones tras pérdida como contexto': None,
    'Paradas': 'Paradas / de reflejos',
    'Paradas de reflejos': 'Paradas / de reflejos (2ª col)',
    'Pases': 'Pases / logrados',
    'Pases al área': 'Pases hacia el área de penalti/precisos',
    'Pases al último tercio': 'Pases en el último tercio / logrados',
    'Pases en profundidad': 'Pases en profundidad / logrados',
    'Pases en profundidad recibidos como contexto': None,
    'Pases en último tercio': 'Pases en el último tercio / logrados',
    'Pases hacia adelante': 'Pases hacia adelante / logrados',
    'Pases hacia adelante/atrás': 'Pases hacia adelante / logrados + Pases hacia atrás / logrados',
    'Pases largos': 'Pases largos / logrados',
    'Pases largos logrados': 'Pases largos / logrados (2ª col)',
    'Pases logrados': 'Pases / logrados (2ª col)', 'Pases recibidos': 'Pases recibidos',
    'Pérdidas': 'Balones perdidos / propia mitad',
    'Pérdidas en propia mitad': 'Balones perdidos / propia mitad (2ª col)',
    'Pérdidas propia mitad': 'Balones perdidos / propia mitad (2ª col)',
    'Recuperaciones': 'Balones recuperados / mitad adv.',
    'Recuperaciones como contexto': 'Balones recuperados / mitad adv.',
    'Regates': 'Regates / logrados', 'Regates logrados': 'Regates / logrados (2ª col)',
    'Remates en contra': 'Remates en contra', 'Salidas': 'Salidas',
    'Saques de meta cortos/largos': 'Saques de meta cortos + Saques de meta largos',
    'Tarjetas': 'Tarjetas amarillas + Tarjetas rojas',
    'Tiros': 'Tiros / logrados', 'Tiros logrados': 'Tiros / logrados (2ª col)',
    'Tiros por pie no disponibles en este archivo': None,
    'Toques en área': 'Toques en el área de penalti',
    'xA': 'xA', 'xCG': 'xCG', 'xG': 'xG',
}
SC = {
    'Acciones decisivas negativas': 'Decisive Actions Negative',
    'Acciones decisivas positivas/negativas': 'Decisive Actions Positive + Negative',
    'Asistencias': 'Assists', 'Asistencias en área': 'Assists in the Box',
    'Calidad del tiro': 'Shot Quality', 'Centros': 'Crosses',
    'Centros precisos': 'Accurate Crosses',
    'centros por zona': 'Early Cross / Late crosses / Cut Back (por tipo, no por zona)',
    'Despejes': None, 'Drible': 'Dribbling', 'Drible exitoso': 'Successful Dribbling',
    'Drible negativo sufrido': 'Negative Suffered Dribbling',
    'Drible sufrido': 'Suffered Dribbling', 'Duelos': 'Duels',
    'Duelos Defensivos': 'Defensive Duels', 'Duelos Defensivos Ganados': 'Defensive Duels Won',
    'Duelos Ofensivos': 'Offensive Duels', 'Duelos Ofensivos Ganados': 'Offensive Duels Won',
    'Duelos aéreos': 'Aerial Duels', 'Duelos aéreos ganados': 'Aerial Duels Won',
    'Duelos defensivos': 'Defensive Duels', 'Duelos defensivos como contexto': 'Defensive Duels',
    'Duelos ganados': 'Duels Won',
    'Enfrentar los tiros a puerta esperados': 'Faced Expected Goals on Target',
    'Entradas': 'Tackles', 'Entradas ganadas': 'Tackles Won',
    'Faltas sufridas': 'Fouls Suffered', 'Fueras de juego': 'Offsides',
    'Ganados': 'Duels Won', 'Ganados/Perdidos': 'Duels Won / Duels Lost in the Offensive Half',
    'Goles': 'Goals', 'Goles de cabeza': 'Head Goals',
    'Goles en área': 'Shots Goal from Inside The Box',
    'Goles evitados': 'GK Goals Prevented', 'Goles evitados por el portero': 'GK Goals Prevented',
    'Goles sufridos por el portero': 'Goals Suffered by Goalkeeper',
    'Jugadas a balón parado concedidas': 'Set Pieces Conceded: *',
    'Lanzamientos': 'Throws', 'Lanzamientos con la mano': 'Throwns by Hand',
    'Lanzamientos exitosos': 'Successful Throws', 'Pared': 'One-Two', 'Pases': 'Passes',
    'Pases claves': 'Killer Passes', 'Pases claves en área': 'Killer Passes in the Box',
    'Pases del portero': 'Goalkeeper Passes', 'Pases en el área': 'Passes in the Box',
    'Pases exitosos del portero': 'Successful Goalkeeper Passes',
    'Pases precisos': 'Accurate Passes', 'Pases recibidos': 'Passes Received',
    'Pases recibidos en área': 'Passes Received in the Box', 'Patadas con el pie': 'Foot Kicks',
    'Pie': 'Foot', 'Posesiones perdidas': 'Lost Possessions',
    'Posesiones perdidas en defensa': 'Lost Possessions in Defensive Half',
    'Recuperaciones': 'Ball Recoveries', 'Recuperaciones del balón': 'Ball Recoveries',
    'Recuperaciones en ataque': 'Ball Recoveries in Offensive Half',
    'Salvadas': 'Saves', 'Salvadas con el pie': 'Foot Saves', 'Salvadas con la mano': 'Hand Saves',
    'Tiro de cabeza': 'Head Shot', 'Tiros': 'Shots', 'Tiros a puerta': 'Shots on Target',
    'Tiros a puerta dentro': 'Shots on Target from Inside the Box',
    'Tiros a puerta desde fuera': 'Shots on Target from Outside the Box',
    'Tiros a puerta sufridos': 'Shots on Target Suffered',
    'Tiros dentro': 'Shots from Inside the Box',
    'Tiros dentro del área': 'Shots from Inside the Box',
    'Tiros desde fuera': 'Shots from Outside the Box',
    'Tiros desde fuera del área': 'Shots from Outside the Box', 'Toques': 'Touches',
    'Toques del portero fuera de propia área': 'Goalkeeper touches outside the penalty box',
    'Toques en área adversaria': 'Touches in opposite box',
    'Toques por zona': 'Touches in the defensive/offensive half, offensive third, box, assist zone',
    'Toques propia mitad': 'Touches in the defensive half',
    'Toques tercio ofensivo': 'Touches in the offensive third',
    'Toques área': 'Touches in opposite box', 'Toques área adversaria': 'Touches in opposite box',
    'goles por origen ABP': 'Goals on Open Play started from Corner / FreeKick / Throw In',
    'xA': 'xA', 'xAs': 'xAs', 'xG': 'xG', 'xGOT': 'xGOT', 'xT': 'xT',
    'xT de pases': 'xT from passes', 'xT en conducción': 'xT from carries',
    'Índice de agresividad': 'Aggression Index',
    'Índice de agresividad como contexto': 'Aggression Index',
}


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


src = openpyxl.load_workbook(D + 'Datos_Scouting_Wyscout-SICS.xlsx', data_only=True)
dj = json.load(open(D + 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json', encoding='utf-8'))
EVC = collections.Counter(' '.join(e['event']['description'].split()) for e in dj['event'])
TGC = collections.Counter(t['description'] for e in dj['event'] for t in e.get('tag', []))
VOCAB = {norm(x) for x in set(EVC) | set(TGC)}

# metadatos del Excel por criterio
meta = {}
for sh in list(src.worksheets)[:-1]:
    for r in sh.iter_rows(min_row=6, values_only=True):
        if r[0]:
            meta[r[0]] = dict(tipo=r[1], objetivo=r[6], kpis=r[10], cobertura=r[11], fuente=r[12])
# mapeo largo, con consolidaciones aplicadas
corr = collections.defaultdict(lambda: collections.defaultdict(list))
for r in src['Correspondencias DB'].iter_rows(min_row=2, values_only=True):
    if not r[0]:
        continue
    cid = CONSOLIDA_EN.get(r[0], r[0])
    if cid in RETIRADOS and cid not in CONSOLIDA_EN.values():
        continue
    if r[3] not in corr[cid][r[2]]:
        corr[cid][r[2]].append(r[3])
for cid, d in NUEVOS.items():
    corr[cid]['Wyscout'] = d['wyscout']
    corr[cid]['SICS'] = d['sics']
    corr[cid]['JSON Eventing'] = d['json']
    meta[cid] = dict(tipo=d['tipo'], objetivo=d['objetivo'], kpis=d['kpis'],
                     cobertura=d['cobertura'], fuente=d['fuente'])


def es_evento_real(ref):
    toks = [t.strip() for t in re.split(r'[;+/]| y |\+', str(ref)) if t.strip()]
    return any(norm(t) in VOCAB for t in toks)


RANK = {'Nula': 0, 'Parcial': 1, 'Completa': 2}


def cov(ok, tot):
    return 'Nula' if (tot == 0 or ok == 0) else ('Completa' if ok == tot else 'Parcial')


# --- ¿se puede resolver SOLO con datos, sin vídeo ni ojeador? ---
# A = sí, completo.   B = con datos pero con reservas.   C = necesita vídeo o tracking.
TIER_TXT = {'A': 'A · completo con datos',
            'B': 'B · datos con reservas',
            'C': 'C · esta fuente no lo resuelve'}

# ---------------------------------------------------------------------------
# EXIGENCIAS: qué distinción exige el TEXTO del criterio, más allá de que las
# métricas citadas existan.
#
# Motivo: el mapeo cita a veces una métrica que existe en el export pero que no
# mide el criterio. Ejemplo: "Tiro exterior" cita 'Tiros' de Wyscout, y esa
# columna existe — pero es el total de tiros, sin separar por zona, así que no
# permite calcular un tiro exterior. Verificar solo la existencia de la columna
# daba un falso "Completa".
#
# Para cada exigencia se declara qué fuente puede satisfacerla:
#   WY   = export de Wyscout (72 columnas, sin coordenadas)
#   CSV  = export agregado de SICS (142 columnas, sin coordenadas)
#   JSON = eventing de SICS (coordenadas XY + secuencias por idGroup)
# ---------------------------------------------------------------------------
# Severidad de la exigencia:
#   'dura'   = el criterio nombra un SUBCONJUNTO (una zona, una parte del cuerpo,
#              un origen) y la fuente solo entrega el total. El número no sería
#              una aproximación: mediría otra cosa. "Tiro exterior" calculado con
#              el total de tiros incluye los remates dentro del área.
#   'blanda' = el criterio pide contexto o secuencia para leerse con fidelidad,
#              pero los totales de la fuente son un proxy defendible. Degrada a B,
#              no a C.
EXIGENCIAS = {
    # --- DURAS: zona de remate ---
    'DM_006': ('Tiros separados por zona (fuera del área)', 'dura', dict(WY=False, CSV=True, JSON=True)),
    'SH_007': ('Tiros separados por zona (fuera del área)', 'dura', dict(WY=False, CSV=True, JSON=True)),
    'TH_005': ('Tiros separados por zona (fuera del área)', 'dura', dict(WY=False, CSV=True, JSON=True)),
    'SH_008': ('Tiros separados por zona (dentro del área)', 'dura', dict(WY=False, CSV=True, JSON=True)),
    'TH_006': ('Tiros separados por zona (dentro del área)', 'dura', dict(WY=False, CSV=True, JSON=True)),
    # --- DURA: parte del cuerpo ---
    'ST_007': ('Remates de cabeza identificados', 'dura', dict(WY=False, CSV=True, JSON=True)),
    # --- DURAS: zona defensiva propia ---
    'CB_001': ('Acciones defensivas dentro del área PROPIA', 'dura', dict(WY=False, CSV=False, JSON=True)),
    'FB_004': ('Acciones defensivas dentro del área PROPIA', 'dura', dict(WY=False, CSV=False, JSON=True)),
    # --- DURA: SICS no tiene despejes en absoluto ---
    'CB_006': ('Despejes, y su punto final', 'dura', dict(WY=True, CSV=False, JSON=False)),
    'FB_008': ('Despejes, y su punto final', 'dura', dict(WY=True, CSV=False, JSON=False)),
    # --- BLANDAS: coordenada de recepción ---
    'SH_004': ('Coordenada de la recepción (entre líneas)', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'TH_001': ('Coordenada de la recepción (entre líneas)', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'WG_003': ('Recepciones por carril interior / medio espacio', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'WG_007': ('Coordenada de ORIGEN de la llegada (carril opuesto)', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'CB_005': ('Duelos lejos de la zona habitual del jugador', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'SH_006': ('Origen de la llegada (entrada desde 2ª línea)', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    # --- BLANDAS: secuencias ---
    'FB_007': ('Red de pases: quién con quién', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'SH_002': ('Red de pases: quién con quién', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'ST_003': ('Paredes y red de pases', 'blanda', dict(WY=False, CSV=True, JSON=True)),
    'FB_009': ('Secuencia pase-pase (pared rival)', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'ST_005': ('Secuencia de acciones dentro del área', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'ST_001': ('Descarga: acción siguiente a la recepción de espaldas', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'DM_002': ('Segundas jugadas: evento posterior a la disputa', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'FB_001': ('Acción defensiva vinculada a un centro rival', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    # --- BLANDAS: presión (además SICS no atribuye Pressure a nadie) ---
    'SH_001': ('Recuperación en los segundos posteriores a la pérdida', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'TH_011': ('Recuperación en los segundos posteriores a la pérdida', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'WG_009': ('Recuperación en los segundos posteriores a la pérdida', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'FB_014': ('Pase con presión rival próxima en el tiempo', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    # --- BLANDAS: balón parado como origen ---
    'CB_010': ('Acciones con origen en ABP', 'blanda', dict(WY=False, CSV=True, JSON=True)),
    'CB_011': ('Acciones con origen en ABP', 'blanda', dict(WY=False, CSV=True, JSON=True)),
    'FB_010': ('Acciones con origen en ABP', 'blanda', dict(WY=False, CSV=True, JSON=True)),
    # --- BLANDAS: tempo ---
    'DM_008': ('Tiempo entre acciones de la misma posesión', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'SH_010': ('Tiempo entre acciones de la misma posesión', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'TH_010': ('Tiempo entre acciones en el último tercio', 'blanda', dict(WY=False, CSV=False, JSON=True)),
    'GK_006': ('Altura/posición de la intervención del arquero', 'blanda', dict(WY=False, CSV=True, JSON=True)),
    # --- NINGUNA FUENTE: haría falta tracking o GPS ---
    'FB_016': ('Velocidad / aceleración del jugador', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'WG_014': ('Velocidad / aceleración del jugador', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'CB_003': ('Distancia continua entre defensores', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'FB_003': ('Distancia continua entre defensores', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'DM_001': ('Ocupación del espacio sin intervenir', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'CB_007': ('Posición preventiva sin generar evento', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'FB_002': ('Cierre del segundo palo sin tocar el balón', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'WG_008': ('Posición sin balón en el lado débil', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'WG_001': ('Pie de ejecución en cada acción', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'WG_002': ('Disciplina posicional sostenida', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'TH_003': ('Disciplina posicional sostenida', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'SH_003': ('Carrera de retorno sin intervención', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'TH_012': ('Carrera de retorno sin intervención', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'WG_010': ('Carrera de retorno sin intervención', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'ST_011': ('Carrera de retorno sin intervención', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'GK_002': ('Decisión de salir o quedarse ante el centro', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'GK_003': ('Situación de mano a mano identificada', 'dura', dict(WY=False, CSV=False, JSON=False)),
    'GK_007': ('Comunicación y liderazgo', 'dura', dict(WY=False, CSV=False, JSON=False)),
}


def exigencia(cid):
    """(texto, severidad, dict por fuente) o (None, None, None) si no exige nada especial."""
    if cid not in EXIGENCIAS:
        return None, None, None
    return EXIGENCIAS[cid]


def tier(cid, cobertura, fuente_ppal, n_citadas, n_disponibles, fuentes_datos):
    """Combina tres cosas: lo que declara el mapeo, lo que existe de verdad en el
    export, y si la fuente puede satisfacer la exigencia del criterio.
    `fuentes_datos` son las claves a consultar: ('WY',) o ('CSV', 'JSON')."""
    if n_citadas == 0 or n_disponibles == 0:
        return 'C'
    txt, sev, quien = exigencia(cid)
    if txt and not any(quien[f] for f in fuentes_datos):
        # la métrica existe, pero no mide el criterio
        if sev == 'dura':
            return 'C'
        base = 'B'          # blanda: el proxy sirve, pero no es medición limpia
    else:
        base = None
    if fuente_ppal == 'Video' or cobertura in ('Parcial', 'Cualitativa'):
        return 'C'
    if base == 'B':
        return 'B'
    completo = n_disponibles == n_citadas
    if cobertura == 'Excelente':
        return 'A' if completo else 'B'
    return 'B'  # 'Buena'


# Criterios cuyo KPI se apoya en eventos que el JSON no atribuye a un jugador.
# Verificado sobre el partido de muestra: los 31 eventos Pressure no tienen
# playerFrom, y 47 de 135 Ball Recovery tampoco (los marcados 'asSOLO', que el
# propio CSV de SICS tampoco reparte).
def nota_fiabilidad(cid):
    refs = ' ; '.join(corr[cid]['JSON Eventing'])
    avisos = []
    if 'Pressure' in refs:
        avisos.append('SICS no atribuye Pressure a ningún jugador (0 de 31 en la muestra)')
    if 'Ball Recovery' in refs or 'Recovery' in refs:
        avisos.append('35 % de las recuperaciones quedan a nivel equipo, sin jugador')
    return ' · '.join(avisos) or '—'


HEAD = PatternFill('solid', fgColor='1F4E79')
TITLE = PatternFill('solid', fgColor='BDD7EE')
NUEVO = PatternFill('solid', fgColor='FFF2CC')
FILL = {'Completa': PatternFill('solid', fgColor='C6EFCE'),
        'Parcial': PatternFill('solid', fgColor='FFEB9C'),
        'Nula': PatternFill('solid', fgColor='FFC7CE')}
HDR = ['#', 'ID', 'Criterio (texto del PDF)', 'Tipo', 'Origen del mapeo',
       '¿SOLO DATOS?\nWyscout', '¿SOLO DATOS?\nSICS',
       'WY:\ncitadas', 'WY:\ndisponibles', 'WY: métricas NO disponibles en el export', 'WY:\ncobertura',
       'SICS-CSV:\ncitadas', 'SICS-CSV:\ndisponibles', 'SICS-CSV: métricas NO disponibles',
       'SICS-CSV:\ncobertura', 'SICS-JSON:\nrefs reales',
       'SICS-JSON: referencias que son derivación, no evento', 'SICS\n(CSV+JSON)', 'Ventaja',
       'Aviso de atribución', 'KPIs recomendados']
TFILL = {'A': PatternFill('solid', fgColor='70AD47'),
         'B': PatternFill('solid', fgColor='FFD966'),
         'C': PatternFill('solid', fgColor='D9D9D9')}
solo_datos = []  # (puesto, id, criterio, tier_wy, tier_sics, faltan_wy, faltan_sics, aviso)

out = openpyxl.Workbook()
res = out.active
res.title = 'Resumen'
por_puesto = collections.OrderedDict()
for pos, cid, texto in CATALOGO:
    por_puesto.setdefault(pos, []).append((cid, texto))

resumen = []
for pos, items in por_puesto.items():
    o = out.create_sheet(pos)
    o['A1'] = pos.upper()
    o['A1'].font = Font(bold=True, size=14)
    o['A1'].fill = TITLE
    o['A2'] = ('Catálogo del PDF. Qué cubre cada proveedor POR SEPARADO, validado contra las '
               'columnas reales de los exports de muestra, no contra el menú de la plataforma.')
    o['A2'].font = Font(italic=True, size=9)
    for j, h in enumerate(HDR, 1):
        c = o.cell(4, j, h)
        c.fill = HEAD
        c.font = Font(bold=True, color='FFFFFF', size=9)
        c.alignment = Alignment(wrap_text=True, vertical='center')
    row, st = 5, collections.Counter()
    for n, (cid, texto) in enumerate(items, 1):
        m = meta[cid]
        wc, sc_, jc = corr[cid]['Wyscout'], corr[cid]['SICS'], corr[cid]['JSON Eventing']
        wok = [x for x in wc if WY.get(x)]
        wno = [x for x in wc if not WY.get(x)]
        sok = [x for x in sc_ if SC.get(x)]
        sno = [x for x in sc_ if not SC.get(x)]
        jok = [x for x in jc if es_evento_real(x)]
        jder = [x for x in jc if not es_evento_real(x)]
        cw, cs = cov(len(wok), len(wc)), cov(len(sok), len(sc_))
        cS = max([cs, cov(len(jok), len(jc))], key=lambda x: RANK[x])
        vent = ('Wyscout' if RANK[cw] > RANK[cS] else
                'SICS' if RANK[cS] > RANK[cw] else
                'Ninguna' if cw == 'Nula' else 'Empate')
        st[('WY', cw)] += 1
        st[('SICS', cS)] += 1
        st[('V', vent)] += 1
        if cid in NUEVOS:
            origen = 'PROPUESTA — el Excel no mapeaba este criterio'
        elif cid == 'ST_009':
            origen = 'Excel (ST_009 + ST_010 consolidados)'
        else:
            origen = 'Excel del club'
        tw = tier(cid, m['cobertura'], m['fuente'], len(wc), len(wok), ('WY',))
        ts = tier(cid, m['cobertura'], m['fuente'], len(sc_), len(sok), ('CSV', 'JSON'))
        aviso = nota_fiabilidad(cid)
        exig_txt = exigencia(cid)[0]
        solo_datos.append((pos, cid, texto, tw, ts, '; '.join(wno) or '—',
                           '; '.join(sno) or '—', aviso, exig_txt or '—'))
        vals = [n, cid, texto, m['tipo'], origen, TIER_TXT[tw], TIER_TXT[ts],
                len(wc), len(wok), '; '.join(wno) or '—', cw,
                len(sc_), len(sok), '; '.join(sno) or '—', cs,
                f'{len(jok)}/{len(jc)}', '; '.join(jder) or '—', cS, vent, aviso, m['kpis']]
        for j, v in enumerate(vals, 1):
            c = o.cell(row, j, v)
            c.alignment = Alignment(wrap_text=True, vertical='top')
            c.font = Font(size=9)
            if j in (11, 15, 18):
                c.fill = FILL[v]
                c.font = Font(size=9, bold=True)
            if j == 19:
                c.font = Font(size=9, bold=True)
            if j == 5 and cid in NUEVOS:
                c.fill = NUEVO
                c.font = Font(size=9, bold=True)
            if j in (6, 7):
                c.fill = TFILL[v[0]]
                c.font = Font(size=9, bold=True)
        row += 1
    for j, wd in enumerate([4, 9, 40, 13, 22, 16, 16, 8, 9, 26, 11, 9, 9, 24, 11, 9, 26, 11, 10, 30, 38], 1):
        o.column_dimensions[get_column_letter(j)].width = wd
    o.freeze_panes = 'C5'
    resumen.append((pos, row - 5, st))

res['A1'] = 'COBERTURA POR FUENTE — WYSCOUT vs SICS, POR PUESTO'
res['A1'].font = Font(bold=True, size=15)
intro = [
    '',
    'Pregunta que responde: si hubiera que quedarse con UNA sola fuente, ¿cuál cubre más criterios del catálogo del club?',
    '',
    'Catálogo: manda 260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx — 91 criterios, 12 perfiles (decisión del club). Donde el Excel de mapeo se apartaba, se',
    'corrigió a favor del PDF (decisión del club, 2026-08-15): se recuperan los dos criterios de desequilibrio del Extremo',
    'y el "Desequilibrio por velocidad" del Lateral; se retiran WG_005, SH_011 y ST_010 (ver hoja Cambios de catálogo).',
    '',
    'Método: para cada criterio se tomaron las métricas que el mapeo cita para cada fuente y se verificó una por una contra',
    'las columnas reales de los exports de muestra (Wyscout: 72 columnas; SICS CSV: 142 columnas; JSON: 46 tipos de evento',
    'y 85 tags distintos, en 171 combinaciones evento-tag). Completa = todas las métricas citadas existen. Parcial = algunas.',
    'Nula = ninguna.',
    'La columna SICS-JSON separa las referencias que son un evento/tag real de las que son una derivación a programar',
    '("coordenadas", "Pass network", "secuencias"): esas últimas son trabajo nuestro, no dato que venga hecho.',
    'Los tres criterios marcados PROPUESTA no venían mapeados en el Excel: el mapeo es propio y hay que validarlo.',
    '',
]
for i, t in enumerate(intro, 2):
    res.cell(i, 1, t).font = Font(size=10)
r0 = len(intro) + 2
cols = ['Puesto', 'Criterios', 'WY Completa', 'WY Parcial', 'WY Nula', 'SICS Completa',
        'SICS Parcial', 'SICS Nula', 'Ventaja WY', 'Ventaja SICS', 'Empate', 'Ninguna']
for j, h in enumerate(cols, 1):
    c = res.cell(r0, j, h)
    c.fill = HEAD
    c.font = Font(bold=True, color='FFFFFF', size=10)
    c.alignment = Alignment(wrap_text=True, horizontal='center')
tot = collections.Counter()
for i, (pos, n, st) in enumerate(resumen, 1):
    vals = ([pos, n] + [st[('WY', k)] for k in ('Completa', 'Parcial', 'Nula')]
            + [st[('SICS', k)] for k in ('Completa', 'Parcial', 'Nula')]
            + [st[('V', k)] for k in ('Wyscout', 'SICS', 'Empate', 'Ninguna')])
    for j, v in enumerate(vals, 1):
        c = res.cell(r0 + i, j, v)
        c.font = Font(size=10)
        c.alignment = Alignment(horizontal='center' if j > 1 else 'left')
    for k in ('Completa', 'Parcial', 'Nula'):
        tot[('WY', k)] += st[('WY', k)]
        tot[('SICS', k)] += st[('SICS', k)]
    for k in ('Wyscout', 'SICS', 'Empate', 'Ninguna'):
        tot[('V', k)] += st[('V', k)]
rt = r0 + len(resumen) + 1
vals = (['TOTAL', sum(n for _, n, _ in resumen)]
        + [tot[('WY', k)] for k in ('Completa', 'Parcial', 'Nula')]
        + [tot[('SICS', k)] for k in ('Completa', 'Parcial', 'Nula')]
        + [tot[('V', k)] for k in ('Wyscout', 'SICS', 'Empate', 'Ninguna')])
for j, v in enumerate(vals, 1):
    c = res.cell(rt, j, v)
    c.font = Font(bold=True, size=10)
    c.fill = TITLE
    c.alignment = Alignment(horizontal='center' if j > 1 else 'left')
for j, wd in enumerate([16, 10, 12, 11, 9, 13, 12, 10, 11, 12, 10, 10], 1):
    res.column_dimensions[get_column_letter(j)].width = wd

nA_amb = sum(1 for r in solo_datos if r[3] == 'A' and r[4] == 'A')
nA_wy = sum(1 for r in solo_datos if r[3] == 'A' and r[4] != 'A')
nA_si = sum(1 for r in solo_datos if r[4] == 'A' and r[3] != 'A')
nB = sum(1 for r in solo_datos if 'B' in (r[3], r[4]) and 'A' not in (r[3], r[4]))
nC = sum(1 for r in solo_datos if r[3] == 'C' and r[4] == 'C')

bloque = [
    '', '¿CUÁNTOS CRITERIOS SE RESUELVEN SOLO CON DATOS?  (detalle en la hoja "Solo datos")', '',
    f'  · Completo con datos en AMBOS proveedores ....... {nA_amb}',
    f'  · Completo solo con Wyscout .................... {nA_wy}',
    f'  · Completo solo con SICS ....................... {nA_si}',
    f'  · Con datos pero con reservas .................. {nB}',
    f'  · Necesita vídeo o tracking en las dos ......... {nC}',
    '',
    '  A = medible sin reservas: las métricas existen Y sirven para medir lo que el criterio dice.',
    '  B = medible, pero el mapeo pide contexto, o falta alguna métrica, o el dato es un proxy.',
    '  C = esa fuente no lo resuelve: va a vídeo, o la métrica citada no mide el criterio.',
    '',
    '  IMPORTANTE: "C" no siempre significa que haga falta vídeo. A veces significa que ESA fuente no puede,',
    '  pero la otra sí. Ejemplo: "Tiro exterior" es C en Wyscout (su export no separa tiros por zona) y A en',
    '  SICS. Los criterios que ninguna fuente resuelve están en el bloque 5.',
    '', 'LO QUE SOLO TIENE WYSCOUT (estructural, no de nombre)', '',
    '  · Despejes — SICS no los tiene ni en el CSV ni en el eventing. Es la única laguna real de SICS y pega en',
    '    Central, Lateral y Arquero (defensa de área, juego aéreo, despejes orientados, ABP defensivo).',
    '  · Interceptaciones como agregado — SICS solo las tiene como evento en el JSON (Intercept), no en el CSV.',
    '  · Carreras en profundidad — no hay equivalente en SICS.',
    '  · xCG (goles esperados concedidos), paradas de reflejos, salidas, cesión al arquero, saques de meta cortos/largos.',
    '  · Pases en profundidad, second assists, duelos por balón perdido.',
    '  · Historial de carrera en un solo archivo: la muestra trae 188 partidos y 13 competiciones del jugador.',
    '', 'LO QUE SOLO TIENE SICS', '',
    '  · Eventing con coordenadas (105x68) y secuencias enlazadas por idGroup: sin esto no hay zonas, ni distancias,',
    '    ni progresión, ni "pase previo al remate". Wyscout, en este formato de export, entrega totales sin contexto espacial.',
    '  · Modelos: xT (y su desglose en pases y conducción), xGOT, xOvA, Shot Quality, Aggression Index, GK Goals Prevented.',
    '  · Toques por zona (mitad propia/rival, tercio ofensivo, área, zona de asistencia).',
    '  · Pared (One-Two), pases clave y pases clave en el área, acciones decisivas +/-, drible negativo sufrido,',
    '    centros por tipo (early / late / cut back), balón parado concedido por tipo.',
    '  · Ambos equipos y todos los jugadores en una sola descarga.',
    '', 'LO QUE NO TIENE NINGUNA DE LAS DOS', '',
    '  · Velocidad y aceleración. Los dos criterios de "desequilibrio por velocidad" (FB_016, WG_014) no son medibles',
    '    con eventing: haría falta tracking o GPS. Lo que hay son proxies de conducción, que dicen que progresó con el',
    '    balón, no a qué velocidad. Candidatos naturales a quedar en manos del ojeador.',
    '', 'LECTURA', '',
    '  · Por número de criterios cubiertos las dos fuentes empatan casi siempre. La diferencia no está en cuántos criterios',
    '    cubren sino en QUÉ permiten hacer: Wyscout cubre mejor el bloque defensivo agregado (despejes, interceptaciones);',
    '    SICS es la única que permite construir métricas propias, porque entrega el evento con coordenadas.',
    '  · Los criterios donde gana Wyscout son casi todos por despejes. Los criterios donde gana SICS son de posicionamiento,',
    '    zona y secuencia — que es justamente donde el catálogo del club tiene sus criterios más difíciles.',
    '  · Para las 5 ligas de fuera de Ecuador la comparación es teórica hasta confirmar cobertura y licencia de cada proveedor.',
    '', 'ADVERTENCIA DE MÉTODO', '',
    '  · Esto mide DISPONIBILIDAD DEL DATO, no calidad ni equivalencia. Wyscout y SICS miden distinto el mismo hecho:',
    '    en el partido de muestra, un jugador tiene 4 regates en Wyscout y 0 en SICS; 11 duelos vs 4. No son intercambiables.',
    '  · Las muestras son de un partido y un jugador. Antes de decidir, repetir sobre varias jornadas.',
]
for i, t in enumerate(bloque):
    res.cell(rt + 2 + i, 1, t).font = Font(size=10, bold=t.isupper() and len(t) > 3)
res.freeze_panes = 'A' + str(r0 + 1)

# --- hoja: qué se resuelve solo con datos ---
sd = out.create_sheet('Solo datos', 1)
sd['A1'] = 'QUÉ CRITERIOS SE RESUELVEN SOLO CON DATOS, POR PROVEEDOR'
sd['A1'].font = Font(bold=True, size=15)
for i, t in enumerate([
    '',
    'Sin vídeo y sin ojeador. Los 91 criterios están todos aquí: primero los que se cubren completos con datos,',
    'después los que necesitan vídeo o tracking. Ninguno se excluye, solo cambian de bloque.',
    '',
    'A = el mapeo lo declara medible sin reservas Y todas sus métricas existen en el export de ese proveedor.',
    'B = medible, pero el propio mapeo pide contexto para leerlo, o a ese proveedor le falta alguna métrica.',
    'C = el mapeo lo manda a vídeo, o el dato solo aproxima el comportamiento, o no hay métricas disponibles.',
    '',
], 2):
    sd.cell(i, 1, t).font = Font(size=10)

SD_HDR = ['Puesto', 'ID', 'Criterio', 'Wyscout', 'SICS',
          'Qué exige el criterio, más allá de que la métrica exista',
          'Le falta a Wyscout', 'Le falta a SICS', 'Aviso de atribución']
bloques = [
    ('BLOQUE 1 — COMPLETO CON DATOS EN LAS DOS FUENTES',
     lambda r: r[3] == 'A' and r[4] == 'A'),
    ('BLOQUE 2 — COMPLETO CON DATOS SOLO CON WYSCOUT',
     lambda r: r[3] == 'A' and r[4] != 'A'),
    ('BLOQUE 3 — COMPLETO CON DATOS SOLO CON SICS',
     lambda r: r[4] == 'A' and r[3] != 'A'),
    ('BLOQUE 4 — CON DATOS, PERO CON RESERVAS (el mapeo pide contexto o falta alguna métrica)',
     lambda r: 'B' in (r[3], r[4]) and 'A' not in (r[3], r[4])),
    ('BLOQUE 5 — NECESITA VÍDEO O TRACKING (ninguna fuente lo resuelve con dato)',
     lambda r: r[3] == 'C' and r[4] == 'C'),
]
fila = 11
for titulo, filtro in bloques:
    items = [r for r in solo_datos if filtro(r)]
    c = sd.cell(fila, 1, f'{titulo}   ({len(items)} criterios)')
    c.font = Font(bold=True, size=11, color='FFFFFF')
    c.fill = HEAD
    for j in range(2, 9):
        sd.cell(fila, j).fill = HEAD
    fila += 1
    for j, h in enumerate(SD_HDR, 1):
        c = sd.cell(fila, j, h)
        c.font = Font(bold=True, size=9)
        c.fill = TITLE
        c.alignment = Alignment(wrap_text=True)
    fila += 1
    for r in items:
        vals = [r[0], r[1], r[2], TIER_TXT[r[3]], TIER_TXT[r[4]], r[8], r[5], r[6], r[7]]
        for j, v in enumerate(vals, 1):
            c = sd.cell(fila, j, v)
            c.font = Font(size=9)
            c.alignment = Alignment(wrap_text=True, vertical='top')
            if j in (4, 5):
                c.fill = TFILL[v[0]]
                c.font = Font(size=9, bold=True)
            if j == 6 and v != '—':
                c.font = Font(size=9, italic=True)
        fila += 1
    fila += 1
for j, wd in enumerate((14, 9, 44, 17, 17, 44, 22, 22, 38), 1):
    sd.column_dimensions[get_column_letter(j)].width = wd

# --- hoja: escenario mixto (documentado, NO recomendado) ---
mx = out.create_sheet('Escenario mixto', 2)
mx['A1'] = 'ESCENARIO MIXTO: ¿QUÉ PASARÍA SI SE USARAN LAS DOS FUENTES A LA VEZ?'
mx['A1'].font = Font(bold=True, size=15)
adv = [
    '',
    'ESTE ESCENARIO NO ES RECOMENDABLE. Se documenta porque el club puede necesitar el dato, no como propuesta.',
    '',
    'Por qué no es recomendable, en concreto: mismo jugador, mismo partido (Londoño, Libertad-UC, 55 min):',
    '      regates    Wyscout 4  ·  SICS 0',
    '      duelos     Wyscout 11 ·  SICS 4',
    '      pases recibidos   Wyscout 15 · SICS 20',
    'No son errores de nadie: son definiciones distintas del mismo hecho. Si el criterio "1x1 defensivo" se',
    'calcula con Wyscout y "desborde" con SICS, los dos scores viven en escalas que no se pueden sumar. El score',
    'del puesto sería una media ponderada de números que no comparten unidad, y el ranking ordenaría jugadores',
    'por el proveedor que los midió tanto como por cómo jugaron.',
    '',
    'Nota (2026-08-30): el club confirmó que SICS y Wyscout tienen cobertura internacional amplia, así que el',
    'argumento de "SICS no llega fuera de Ecuador" ya no aplica. Lo que sí sigue en pie es lo de arriba: las',
    'definiciones son incompatibles, y por eso se construye UN MODELO POR PROVEEDOR en vez de mezclarlos.',
    '',
    'Si aun así se decidiera mezclar, el mínimo exigible sería: (1) que cada criterio declare su fuente en el',
    'informe, (2) que el z-score se calcule dentro de la misma fuente y liga, y (3) que NUNCA se comparen dos',
    'jugadores medidos con proveedores distintos en un mismo ranking.',
    '',
]
for i, t in enumerate(adv, 2):
    c = mx.cell(i, 1, t)
    c.font = Font(size=10, bold=(i == 3))
fila = len(adv) + 2
mx.cell(fila, 1, 'CUÁNTOS CRITERIOS SE CUBRIRÍAN, POR ESCENARIO').font = Font(bold=True, size=12)
fila += 1
cab = ['Escenario', 'Criterios completos con datos (A)', 'Con reservas (B)',
       'Sin datos (C)', 'Sobre 91']
for j, h in enumerate(cab, 1):
    c = mx.cell(fila, j, h)
    c.fill = HEAD
    c.font = Font(bold=True, color='FFFFFF', size=10)
    c.alignment = Alignment(wrap_text=True, horizontal='center')
fila += 1


def cuenta(sel):
    a = sum(1 for r in solo_datos if sel(r) == 'A')
    b = sum(1 for r in solo_datos if sel(r) == 'B')
    c = sum(1 for r in solo_datos if sel(r) == 'C')
    return a, b, c


escenarios = [
    ('Solo Wyscout', lambda r: r[3]),
    ('Solo SICS (CSV + JSON)', lambda r: r[4]),
    ('MIXTO: la mejor de las dos por criterio',
     lambda r: max([r[3], r[4]], key=lambda t: {'C': 0, 'B': 1, 'A': 2}[t])),
]
for nombre, sel in escenarios:
    a, b, c = cuenta(sel)
    vals = [nombre, a, b, c, 92]
    for j, v in enumerate(vals, 1):
        cc = mx.cell(fila, j, v)
        cc.font = Font(size=10, bold=nombre.startswith('MIXTO'))
        cc.alignment = Alignment(horizontal='center' if j > 1 else 'left')
        if nombre.startswith('MIXTO'):
            cc.fill = NUEVO
    fila += 1
fila += 1

mx.cell(fila, 1, 'QUÉ APORTA CADA FUENTE QUE LA OTRA NO — criterio por criterio').font = Font(bold=True, size=12)
fila += 2
solo_wy = [r for r in solo_datos if r[3] == 'A' and r[4] != 'A']
solo_si = [r for r in solo_datos if r[4] == 'A' and r[3] != 'A']
for titulo, lista, nota in [
    (f'SOLO WYSCOUT lo cubre completo  ({len(solo_wy)} criterios)', solo_wy,
     'Si se eligiera SICS, estos criterios bajarían de nivel.'),
    (f'SOLO SICS lo cubre completo  ({len(solo_si)} criterios)', solo_si,
     'Si se eligiera Wyscout, estos criterios bajarían de nivel.'),
]:
    c = mx.cell(fila, 1, titulo)
    c.font = Font(bold=True, size=11, color='FFFFFF')
    c.fill = HEAD
    for j in range(2, 7):
        mx.cell(fila, j).fill = HEAD
    fila += 1
    mx.cell(fila, 1, nota).font = Font(italic=True, size=9)
    fila += 1
    for h, j in zip(['Puesto', 'ID', 'Criterio', 'Wyscout', 'SICS', 'Motivo'], range(1, 7)):
        c = mx.cell(fila, j, h)
        c.fill = TITLE
        c.font = Font(bold=True, size=9)
    fila += 1
    for r in lista:
        motivo = r[8] if r[8] != '—' else (f'a SICS le falta: {r[6]}' if r[3] == 'A' else f'a Wyscout le falta: {r[5]}')
        for j, v in enumerate([r[0], r[1], r[2], TIER_TXT[r[3]], TIER_TXT[r[4]], motivo], 1):
            c = mx.cell(fila, j, v)
            c.font = Font(size=9)
            c.alignment = Alignment(wrap_text=True, vertical='top')
            if j in (4, 5):
                c.fill = TFILL[v[0]]
                c.font = Font(size=9, bold=True)
        fila += 1
    fila += 1
for j, wd in enumerate((14, 9, 44, 17, 17, 52), 1):
    mx.column_dimensions[get_column_letter(j)].width = wd

# --- hoja: qué exige coordenadas ---
co = out.create_sheet('Necesitan coordenadas', 3)
co['A1'] = 'QUÉ CRITERIOS NECESITAN COORDENADAS O SECUENCIAS'
co['A1'].font = Font(bold=True, size=15)
for i, t in enumerate([
    '',
    'Las coordenadas XY existen SOLO en el JSON de eventing de SICS. Ni el export de Wyscout ni el CSV de SICS',
    'las traen: los dos entregan totales por partido.',
    '',
    'Pero "necesitar coordenadas" no es lo mismo que "el mapeo las menciona". Muchas veces el proveedor ya hizo',
    'el filtro de zona y entrega la columna agregada: "Toques en el área de penalti" de Wyscout YA es un filtro',
    'espacial, y no hace falta recalcularlo desde el evento. Por eso aquí solo están los criterios donde ningún',
    'agregado resuelve la exigencia.',
    '',
    'Columna "¿lo resuelve?": qué haría falta para cumplir el criterio, no qué menciona el mapeo.',
    '',
], 2):
    co.cell(i, 1, t).font = Font(size=10)
fila = 13
grupos = [
    ('LO RESUELVE EL AGREGADO DE SICS (CSV) — no hacen falta coordenadas',
     lambda q: not q['WY'] and q['CSV']),
    ('SOLO LO RESUELVE EL EVENTING (JSON) — hacen falta coordenadas o secuencias',
     lambda q: not q['WY'] and not q['CSV'] and q['JSON']),
    ('NO LO RESUELVE NINGUNA FUENTE — haría falta tracking o GPS',
     lambda q: not q['WY'] and not q['CSV'] and not q['JSON']),
]
meta_pos = {cid: pos for pos, cid, _ in CATALOGO}
meta_txt = {cid: txt for _, cid, txt in CATALOGO}
for titulo, filtro in grupos:
    items = [(cid, t, q) for cid, (t, sev, q) in EXIGENCIAS.items() if filtro(q) and cid in meta_pos]
    items.sort(key=lambda x: [c for _, c, _ in CATALOGO].index(x[0]))
    c = co.cell(fila, 1, f'{titulo}   ({len(items)})')
    c.font = Font(bold=True, size=11, color='FFFFFF')
    c.fill = HEAD
    for j in range(2, 5):
        co.cell(fila, j).fill = HEAD
    fila += 1
    for h, j in zip(['Puesto', 'ID', 'Criterio', 'Qué exige'], range(1, 5)):
        c = co.cell(fila, j, h)
        c.fill = TITLE
        c.font = Font(bold=True, size=9)
    fila += 1
    for cid, t, q in items:
        for j, v in enumerate([meta_pos[cid], cid, meta_txt[cid], t], 1):
            c = co.cell(fila, j, v)
            c.font = Font(size=9)
            c.alignment = Alignment(wrap_text=True, vertical='top')
        fila += 1
    fila += 1
for j, wd in enumerate((14, 9, 50, 52), 1):
    co.column_dimensions[get_column_letter(j)].width = wd

# --- hoja de cambios de catálogo ---
ch = out.create_sheet('Cambios de catálogo')
ch['A1'] = 'CATÁLOGO: MANDA EL PDF (decisión del club, 2026-08-15)'
ch['A1'].font = Font(bold=True, size=13)
ch.append([])
ch.append(['Acción', 'ID', 'Criterio', 'Motivo'])
for j in range(1, 5):
    c = ch.cell(3, j)
    c.fill = HEAD
    c.font = Font(bold=True, color='FFFFFF')
for cid, d in NUEVOS.items():
    pos = next(p for p, i, _ in CATALOGO if i == cid)
    txt = next(t for _, i, t in CATALOGO if i == cid)
    ch.append(['AÑADIDO', cid, f'{pos} · {txt}',
               'Está en el PDF y el Excel no lo mapeaba. Mapeo propuesto por nosotros, a validar.'])
for cid, motivo in RETIRADOS.items():
    ch.append(['RETIRADO', cid, motivo.split(':')[0], motivo.split(':', 1)[1].strip()])
for j, wd in enumerate((12, 10, 46, 86), 1):
    ch.column_dimensions[get_column_letter(j)].width = wd
for r in ch.iter_rows(min_row=4):
    for c in r:
        c.alignment = Alignment(wrap_text=True, vertical='top')
        c.font = Font(size=10)
    r[0].fill = NUEVO if r[0].value == 'AÑADIDO' else FILL['Nula']

dw = out.create_sheet('Diccionario Wyscout')
dw.append(['Métrica citada en el mapeo', 'Columna real del export', '¿Disponible?'])
for k in sorted(WY):
    dw.append([k, WY[k] or '—', 'Sí' if WY[k] else 'NO'])
ds = out.create_sheet('Diccionario SICS')
ds.append(['Métrica citada en el mapeo (ES)', 'Columna real del CSV (EN)', '¿Disponible?'])
for k in sorted(SC):
    ds.append([k, SC[k] or '—', 'Sí' if SC[k] else 'NO'])
for sheet, w in ((dw, (52, 58, 14)), (ds, (46, 64, 14))):
    for j, x in enumerate(w, 1):
        sheet.column_dimensions[get_column_letter(j)].width = x
    for j in range(1, 4):
        c = sheet.cell(1, j)
        c.fill = HEAD
        c.font = Font(bold=True, color='FFFFFF')
    for r in sheet.iter_rows(min_row=2):
        if r[2].value == 'NO':
            for c in r:
                c.fill = FILL['Nula']

vj = out.create_sheet('Vocabulario JSON')
vj.append(['Tipo', 'Nombre', 'Ocurrencias en el partido de muestra'])
for n, c in EVC.most_common():
    vj.append(['Evento', n, c])
for n, c in TGC.most_common():
    vj.append(['Tag', n, c])
for j, x in enumerate((10, 46, 32), 1):
    vj.column_dimensions[get_column_letter(j)].width = x
for j in range(1, 4):
    c = vj.cell(1, j)
    c.fill = HEAD
    c.font = Font(bold=True, color='FFFFFF')

out.save(OUT)
print('guardado:', OUT)
for pos, n, st in resumen:
    print(f'{pos:<12} n={n:>2} | WY:', {k[1]: v for k, v in st.items() if k[0] == 'WY'},
          '| SICS:', {k[1]: v for k, v in st.items() if k[0] == 'SICS'})
print('TOTAL criterios:', sum(n for _, n, _ in resumen))
print('WY:', {k[1]: v for k, v in tot.items() if k[0] == 'WY'})
print('SICS:', {k[1]: v for k, v in tot.items() if k[0] == 'SICS'})
print('VENTAJA:', {k[1]: v for k, v in tot.items() if k[0] == 'V'})
print('cobertura declarada:', collections.Counter(meta[c]['cobertura'] for _, c, _ in CATALOGO))
print('fuente ppal Video:', sum(1 for _, c, _ in CATALOGO if meta[c]['fuente'] == 'Video'))
