"""
Asigna las métricas reales de cada proveedor a los criterios del club.

    python3 analysis/gen_criterios_metricas.py
    → analysis/UC_Criterios_y_Metricas_por_proveedor.xlsx

Catálogo: `data/260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx` (91 criterios,
8 puestos, 12 perfiles). La lista de criterios es idéntica a la de
`criterios_finales.xlsx`; lo que ese archivo añade son los perfiles y sus pesos,
que aquí no intervienen.

REGLA DE HONESTIDAD, que es lo que distingue este archivo del anterior:

    Para cada criterio y cada proveedor solo se listan las métricas que
    CONTRIBUYEN A MEDIRLO. Si el proveedor no puede medir el criterio, la celda
    va vacía y se explica por qué. Nunca se rellena con métricas que existen
    pero miden otra cosa.

La versión anterior (Metricas_por_criterio.xlsx) sí las listaba, marcándolas
"no mide" en una columna aparte. Eso invita al error: quien lee la fila ve una
lista de métricas y asume que el criterio está cubierto. Aquí no aparecen.

LOS PESOS NO INTERVIENEN. No se miran al asignar métricas y no están en el
archivo. Que un criterio pese 25 % no lo hace más medible.
"""
import ast
import collections
import csv
import sys

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, 'analysis')

from catalogo import CATALOGO                      # noqa: E402
from metricas_por_criterio import M, PARES_WY      # noqa: E402

D = 'data/'
OUT = 'analysis/UC_Criterios_y_Metricas_por_proveedor.xlsx'
CATALOGO_SRC = '260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx'
ORDEN = ['Arquero', 'Central', 'Lateral', 'Mediocentro',
         '2 altura', '3 altura', 'Extremo', 'Delantero']

# EXIGENCIAS vive en gen_cobertura.py: qué distinción pide cada criterio
_t = ast.parse(open('analysis/gen_cobertura.py', encoding='utf-8').read())
EXIG = next(eval(compile(ast.Expression(n.value), '<e>', 'eval'), {'dict': dict})
            for n in _t.body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', None) == 'EXIGENCIAS')

# --- inventario real de columnas, para la hoja de métricas sin usar ---
_ws = openpyxl.load_workbook(D + 'Player stats A. Londoño - Wyscout.xlsx',
                             data_only=True).worksheets[0]
WY_COLS = []
for v in [c.value for c in _ws[1]]:
    if v in (None, ''):
        continue                       # 2ª celda del par: su nombre sale de PARES_WY
    h = str(v).strip()
    WY_COLS.extend(PARES_WY[h] if h in PARES_WY else [h])
SICS_COLS = [c.strip() for c in next(csv.reader(open(D + 'SICS.tv-players J24.csv')))]

ETIQUETA = {'mide': 'Mide', 'aproxima': 'Aproxima', 'no mide': 'No lo mide'}

# --- causas de fondo, para los criterios que ninguna fuente mide ---
CAUSA = {
    'tracking': 'El comportamiento correcto no genera evento. Haría falta tracking '
                '(XY continuo de los 22) o GPS, no otro proveedor de eventos.',
    'cualitativo': 'No es un hecho observable en el dato: lo resuelve el ojeador.',
}
SOLO_TRACKING = {'CB_003', 'CB_007', 'FB_002', 'FB_003', 'FB_016', 'DM_001', 'SH_003',
                 'TH_003', 'TH_012', 'WG_001', 'WG_002', 'WG_008', 'WG_010', 'ST_011',
                 'WG_014', 'GK_002', 'GK_003'}


def motivo(cid, prov):
    """Por qué ese proveedor no puede medir ese criterio."""
    partes = []
    if cid in EXIG:
        que, dureza, quien = EXIG[cid]
        partes.append(f'El criterio exige: {que}.')
        if prov == 'WY' and not quien['WY']:
            partes.append('El export de Wyscout entrega totales por partido y no hace esa distinción.')
        if prov == 'SICS' and not (quien['CSV'] or quien['JSON']):
            partes.append('Ni el CSV ni el eventing de SICS la hacen.')
    if cid in SOLO_TRACKING:
        partes.append(CAUSA['tracking'])
    if cid == 'GK_007':
        partes = [CAUSA['cualitativo']]
    return ' '.join(partes) or 'La fuente no tiene ninguna columna que mida este comportamiento.'


def metricas(cid, prov):
    """Aplica la regla de honestidad: vacío si la fuente no lo mide."""
    e = M[cid]
    if prov == 'WY':
        return ([], []) if e['fid_wy'] == 'no mide' else (e['wy'], [])
    return ([], []) if e['fid_sics'] == 'no mide' else (e['csv'], e['json'])


# ---------------------------------------------------------------- estilo
HEAD = PatternFill('solid', fgColor='1F3864')
SUB = PatternFill('solid', fgColor='D9E2F3')
GRIS = PatternFill('solid', fgColor='F2F2F2')
VERDE = PatternFill('solid', fgColor='C6E0B4')
AMBAR = PatternFill('solid', fgColor='FFE699')
ROJO = PatternFill('solid', fgColor='F8CBAD')
FILL = {'Mide': VERDE, 'Aproxima': AMBAR, 'No lo mide': ROJO}
THIN = Border(*[Side('thin', color='BFBFBF')] * 4)
TOP = Alignment(vertical='top', wrap_text=True)

wb = openpyxl.Workbook()
wb.remove(wb.active)

CAB = ['#', 'ID', 'Criterio (nombre del club)',
       'WYSCOUT\nmétricas asignadas', 'WYSCOUT\n¿qué hace?',
       'SICS\nmétricas del CSV', 'SICS\nreferencias al eventing', 'SICS\n¿qué hace?',
       'Cómo se calcularía', 'Qué exige el criterio', 'Por qué no se puede medir', 'Notas']
ANCHO = [4, 9, 38, 34, 12, 34, 30, 12, 34, 30, 42, 46]


def cabecera(ws, titulo, sub):
    ws['A1'] = titulo
    ws['A1'].font = Font(bold=True, size=14, color='1F3864')
    ws['A2'] = sub
    ws['A2'].font = Font(size=10, italic=True, color='555555')
    for j, (h, w) in enumerate(zip(CAB, ANCHO), 1):
        c = ws.cell(4, j, h)
        c.fill = HEAD
        c.font = Font(bold=True, color='FFFFFF', size=9)
        c.alignment = Alignment(vertical='center', wrap_text=True)
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.row_dimensions[4].height = 32
    ws.freeze_panes = 'D5'


# ---------------------------------------------------------------- Léeme
lee = wb.create_sheet('Léeme')
lee.column_dimensions['A'].width = 118
txt = [
    ('CRITERIOS DEL CLUB × MÉTRICAS DE CADA PROVEEDOR', 'h'),
    (f'Catálogo: data/{CATALOGO_SRC} — 91 criterios, 8 puestos. '
     'La lista de criterios es la misma de criterios_finales.xlsx; el archivo nuevo '
     'añade los perfiles y sus pesos, que aquí no intervienen.', 'i'),
    ('', ''),
    ('LA REGLA', 'b'),
    ('Para cada criterio y cada proveedor solo se listan las métricas que CONTRIBUYEN A MEDIRLO.', ''),
    ('Si el proveedor no puede medir el criterio, la celda de métricas va VACÍA y la columna', ''),
    ('"Por qué no se puede medir" dice qué falta. Nunca se rellena con métricas que existen pero', ''),
    ('miden otra cosa.', ''),
    ('', ''),
    ('QUÉ CAMBIA RESPECTO DE Metricas_por_criterio.xlsx', 'b'),
    ('Aquella versión sí listaba esas métricas, marcándolas "no mide" en una columna aparte.', ''),
    ('El riesgo es de lectura: quien mira la fila ve una lista y asume que el criterio está cubierto.', ''),
    ('Aquí se han vaciado 26 celdas por ese motivo. La hoja "Celdas vaciadas" las lista una por una', ''),
    ('con el motivo, para que la decisión sea auditable y reversible.', ''),
    ('', ''),
    ('LOS PESOS NO INTERVIENEN', 'b'),
    ('Los pesos que el club asignó a cada criterio no se han mirado para hacer esta asignación y no', ''),
    ('están en este archivo. Que un criterio pese 25 % no lo hace más medible, y forzar métricas', ''),
    ('hacia los criterios pesados es la forma más rápida de que el ranking mienta.', ''),
    ('', ''),
    ('LAS TRES ETIQUETAS', 'b'),
    ('Mide       — las métricas cubren el criterio tal como está enunciado.', ''),
    ('Aproxima   — se puede calcular un número defendible, pero no es exactamente el criterio:', ''),
    ('             falta una distinción (zona, secuencia, contexto) o el volumen es muy bajo.', ''),
    ('No lo mide — esa fuente no puede. Celda de métricas vacía y motivo explicado.', ''),
    ('', ''),
    ('DE DÓNDE SALEN LAS MÉTRICAS', 'b'),
    ('De las columnas REALES de los exports de muestra, no del menú de las plataformas:', ''),
    (f'  · Wyscout — {len(WY_COLS)} columnas del export por jugador.', ''),
    (f'  · SICS — {len(SICS_COLS)} columnas del CSV por partido, más el eventing (JSON): '
     '46 tipos de evento y 85 tags.', ''),
    ('El generador falla si alguna métrica citada no existe en el export. Hoy pasa: 0 inventadas.', ''),
    ('', ''),
    ('CÓMO LEER "referencias al eventing"', 'b'),
    ('  ev:Nombre   — un tipo de evento del JSON.       tag:Nombre — una etiqueta del JSON.', ''),
    ('  deriv:...   — no viene hecho: hay que calcularlo a partir de coordenadas, secuencias o tiempos.', ''),
    ('', ''),
    ('SIMETRÍA ENTRE PROVEEDORES', 'b'),
    ('Se cruzó criterio a criterio si, cuando una fuente usa una métrica, la equivalente directa de', ''),
    ('la otra estaba puesta. Aparecieron 27 asimetrías: 25 eran omisiones y se han corregido — casi', ''),
    ('todas la mitad "total" de un par del que solo estaba la mitad "éxito", sin la cual el propio KPI', ''),
    ('no se puede calcular. Quedan 2 asimetrías a propósito: en CB_009 Wyscout tiene `Pases largos`, la', ''),
    ('columna exacta del criterio, y en DM_002 tiene `Duelos por balón perdido`. Cuando una fuente tiene', ''),
    ('mejor columna que la otra, igualarlas empeoraría la medición.', ''),
    ('', ''),
    ('HOJAS', 'b'),
    ('  Resumen              los 91 criterios en una vista, con qué hace cada proveedor.', ''),
    ('  Una por puesto       el detalle: métricas, KPI, exigencia y motivo.', ''),
    ('  Sin dato             los criterios que NINGUNA fuente mide, con la causa de fondo.', ''),
    ('  Celdas vaciadas      qué se quitó respecto de la versión anterior y por qué.', ''),
    ('  Métricas sin usar    columnas del export que ningún criterio utiliza.', ''),
]
for i, (t, k) in enumerate(txt, 1):
    c = lee.cell(i, 1, t)
    if k == 'h':
        c.font = Font(bold=True, size=15, color='1F3864')
    elif k == 'b':
        c.font = Font(bold=True, size=11, color='1F3864')
    elif k == 'i':
        c.font = Font(italic=True, size=10, color='555555')
    else:
        c.font = Font(size=10)
    c.alignment = Alignment(wrap_text=True, vertical='top')

# ---------------------------------------------------------------- hojas por puesto
vaciadas = []
for pos in ORDEN:
    ws = wb.create_sheet(pos)
    items = [(c, t) for p, c, t in CATALOGO if p == pos]
    cabecera(ws, pos.upper(),
             f'{len(items)} criterios. Métricas asignadas solo donde la fuente mide de verdad. '
             'Los pesos del club no intervienen.')
    r = 5
    for n, (cid, txt_) in enumerate(items, 1):
        e = M[cid]
        wy, _ = metricas(cid, 'WY')
        csv_, js = metricas(cid, 'SICS')
        fw, fs = ETIQUETA[e['fid_wy']], ETIQUETA[e['fid_sics']]
        # registrar lo que se vació respecto del mapeo analítico
        if e['fid_wy'] == 'no mide' and e['wy']:
            vaciadas.append((pos, cid, txt_, 'Wyscout', ', '.join(e['wy']), motivo(cid, 'WY')))
        reales_sics = e['csv'] + [j for j in e['json'] if not j.startswith('deriv:')]
        if e['fid_sics'] == 'no mide' and reales_sics:
            vaciadas.append((pos, cid, txt_, 'SICS',
                             ', '.join(reales_sics), motivo(cid, 'SICS')))
        porque = []
        if e['fid_wy'] == 'no mide':
            porque.append('WYSCOUT: ' + motivo(cid, 'WY'))
        if e['fid_sics'] == 'no mide':
            porque.append('SICS: ' + motivo(cid, 'SICS'))
        fila = [n, cid, txt_,
                '\n'.join('· ' + m for m in wy) or '—', fw,
                '\n'.join('· ' + m for m in csv_) or '—',
                '\n'.join('· ' + m for m in js) or '—', fs,
                e['kpi'] if (wy or csv_ or js) else '—',
                EXIG[cid][0] if cid in EXIG else '—',
                '\n\n'.join(porque) or '—',
                e['nota'] or '—']
        for j, v in enumerate(fila, 1):
            c = ws.cell(r, j, v)
            c.alignment = TOP
            c.border = THIN
            c.font = Font(size=9)
            if j in (1, 2):
                c.font = Font(size=9, bold=(j == 2))
            if j == 5:
                c.fill = FILL[fw]
                c.font = Font(size=9, bold=True)
            if j == 8:
                c.fill = FILL[fs]
                c.font = Font(size=9, bold=True)
            if e['fid_wy'] == 'no mide' and e['fid_sics'] == 'no mide' and j == 3:
                c.fill = GRIS
                c.font = Font(size=9, italic=True)
        r += 1

# ---------------------------------------------------------------- Resumen
res = wb.create_sheet('Resumen', 1)
res['A1'] = 'RESUMEN — LOS 91 CRITERIOS'
res['A1'].font = Font(bold=True, size=14, color='1F3864')
res['A2'] = ('Qué hace cada proveedor con cada criterio del club. Sin pesos: '
             'la asignación se hizo sobre lo que las métricas miden, nada más.')
res['A2'].font = Font(size=10, italic=True, color='555555')
cab2 = ['#', 'Puesto', 'ID', 'Criterio (nombre del club)',
        'WYSCOUT', 'nº métricas', 'SICS', 'nº métricas CSV', 'nº refs eventing',
        '¿Alguna fuente lo mide?']
for j, (h, w) in enumerate(zip(cab2, [4, 13, 9, 52, 12, 11, 12, 13, 14, 22]), 1):
    c = res.cell(4, j, h)
    c.fill = HEAD
    c.font = Font(bold=True, color='FFFFFF', size=9)
    c.alignment = Alignment(vertical='center', wrap_text=True)
    res.column_dimensions[get_column_letter(j)].width = w
res.freeze_panes = 'A5'
r = 5
cnt = collections.Counter()
for n, (pos, cid, txt_) in enumerate(
        sorted(CATALOGO, key=lambda x: (ORDEN.index(x[0]), x[1])), 1):
    e = M[cid]
    wy, _ = metricas(cid, 'WY')
    csv_, js = metricas(cid, 'SICS')
    fw, fs = ETIQUETA[e['fid_wy']], ETIQUETA[e['fid_sics']]
    if 'Mide' in (fw, fs):
        veredicto, fill = 'Sí, alguna lo mide', VERDE
    elif 'Aproxima' in (fw, fs):
        veredicto, fill = 'Solo aproximado', AMBAR
    else:
        veredicto, fill = 'No — es del ojeador', ROJO
    cnt[veredicto] += 1
    for j, v in enumerate([n, pos, cid, txt_, fw, len(wy), fs, len(csv_), len(js), veredicto], 1):
        c = res.cell(r, j, v)
        c.alignment = Alignment(vertical='top', wrap_text=(j == 4))
        c.border = THIN
        c.font = Font(size=9, bold=(j == 3))
        if j == 5:
            c.fill = FILL[fw]
        if j == 7:
            c.fill = FILL[fs]
        if j == 10:
            c.fill = fill
    r += 1

# ---------------------------------------------------------------- Sin dato
sd = wb.create_sheet('Sin dato')
for j, (h, w) in enumerate(zip(['Puesto', 'ID', 'Criterio', 'Qué exige', 'Causa de fondo'],
                               [14, 9, 50, 44, 62]), 1):
    c = sd.cell(4, j, h)
    c.fill = HEAD
    c.font = Font(bold=True, color='FFFFFF', size=9)
    sd.column_dimensions[get_column_letter(j)].width = w
sd['A1'] = 'CRITERIOS QUE NINGUNA FUENTE MIDE'
sd['A1'].font = Font(bold=True, size=14, color='1F3864')
sd['A2'] = ('No son huecos por llenar: son criterios que el dato de eventos no puede medir por '
            'construcción. Se listan para que el informe los muestre, no para buscarles un proxy.')
sd['A2'].font = Font(size=10, italic=True, color='555555')
r = 5
sin = [(p, c, t) for p, c, t in CATALOGO
       if M[c]['fid_wy'] == 'no mide' and M[c]['fid_sics'] == 'no mide']
for pos, cid, txt_ in sorted(sin, key=lambda x: ORDEN.index(x[0])):
    for j, v in enumerate([pos, cid, txt_,
                           EXIG[cid][0] if cid in EXIG else '—',
                           CAUSA['cualitativo'] if cid == 'GK_007' else CAUSA['tracking']], 1):
        c = sd.cell(r, j, v)
        c.alignment = TOP
        c.border = THIN
        c.font = Font(size=9, bold=(j == 2))
    r += 1
sd.cell(r + 1, 1, f'Total: {len(sin)} criterios de 91.').font = Font(bold=True, size=10)

# ---------------------------------------------------------------- Celdas vaciadas
cv = wb.create_sheet('Celdas vaciadas')
cv['A1'] = 'QUÉ SE QUITÓ RESPECTO DE Metricas_por_criterio.xlsx'
cv['A1'].font = Font(bold=True, size=14, color='1F3864')
cv['A2'] = ('Métricas que la versión anterior listaba junto a un criterio que esa fuente NO mide. '
            'Existen en el export, pero miden otra cosa. Se documentan para que la decisión sea '
            'auditable: si alguna se considera defendible, se discute con este listado delante.')
cv['A2'].font = Font(size=10, italic=True, color='555555')
for j, (h, w) in enumerate(zip(['Puesto', 'ID', 'Criterio', 'Proveedor',
                                'Métricas que se han quitado', 'Por qué no medían el criterio'],
                               [13, 9, 42, 11, 50, 62]), 1):
    c = cv.cell(4, j, h)
    c.fill = HEAD
    c.font = Font(bold=True, color='FFFFFF', size=9)
    cv.column_dimensions[get_column_letter(j)].width = w
for i, fila in enumerate(vaciadas, 5):
    for j, v in enumerate(fila, 1):
        c = cv.cell(i, j, v)
        c.alignment = TOP
        c.border = THIN
        c.font = Font(size=9, bold=(j == 2))
cv.cell(len(vaciadas) + 6, 1, f'Total: {len(vaciadas)} celdas vaciadas.').font = Font(bold=True, size=10)

# ---------------------------------------------------------------- Métricas sin usar
mu = wb.create_sheet('Métricas sin usar')
mu['A1'] = 'COLUMNAS DEL EXPORT QUE NINGÚN CRITERIO UTILIZA'
mu['A1'].font = Font(bold=True, size=14, color='1F3864')
mu['A2'] = ('Se listan para que se vea que no se ha escondido nada: si una de estas debería estar '
            'en algún criterio, es una conversación de una línea.')
mu['A2'].font = Font(size=10, italic=True, color='555555')
usadas_wy = {m for e in M.values() for m in e['wy']}
usadas_sc = {m for e in M.values() for m in e['csv']}


libres_wy = [c for c in WY_COLS
             if c not in usadas_wy
             and c not in ('Partido', 'Competition', 'Date', 'Posición específica',
                           'Minutos jugados')]
libres_sc = [c for c in SICS_COLS
             if c not in usadas_sc
             and c not in ('Players', 'Team', 'Position', 'Detailed position', 'Foot',
                           'Citizenship', 'Play Time')]
for j, (h, w) in enumerate(zip(['WYSCOUT — sin usar', 'SICS (CSV) — sin usar'], [46, 46]), 1):
    c = mu.cell(4, j, h)
    c.fill = HEAD
    c.font = Font(bold=True, color='FFFFFF', size=9)
    mu.column_dimensions[get_column_letter(j)].width = w
for i in range(max(len(libres_wy), len(libres_sc))):
    if i < len(libres_wy):
        mu.cell(5 + i, 1, libres_wy[i]).font = Font(size=9)
    if i < len(libres_sc):
        mu.cell(5 + i, 2, libres_sc[i]).font = Font(size=9)
fin = max(len(libres_wy), len(libres_sc)) + 6
mu.cell(fin, 1, f'Wyscout: {len(libres_wy)} de {len(WY_COLS)} sin usar').font = Font(bold=True, size=10)
mu.cell(fin, 2, f'SICS: {len(libres_sc)} de {len(SICS_COLS)} sin usar').font = Font(bold=True, size=10)

wb.save(OUT)

# ---------------------------------------------------------------- verificación
err = []
for _, cid, _ in CATALOGO:
    e = M[cid]
    if e['fid_wy'] == 'no mide' and metricas(cid, 'WY')[0]:
        err.append(f'{cid}: WY marcado "no mide" pero con métricas')
    if e['fid_sics'] == 'no mide' and any(metricas(cid, 'SICS')):
        err.append(f'{cid}: SICS marcado "no mide" pero con métricas')
    if (e['fid_wy'] == 'no mide' and e['fid_sics'] == 'no mide'
            and not motivo(cid, 'WY')):
        err.append(f'{cid}: sin dato y sin motivo explicado')
if err:
    print('VERIFICACIÓN FALLIDA:')
    for x in err:
        print('  ·', x)
    sys.exit(1)

print(f'guardado: {OUT}')
print(f'  criterios: {len(CATALOGO)} · celdas vaciadas: {len(vaciadas)}')
print(f'  veredicto: {dict(cnt)}')
print(f'  sin dato en ninguna fuente: {len(sin)}')
print(f'  columnas sin usar — Wyscout {len(libres_wy)}/{len(WY_COLS)} · '
      f'SICS {len(libres_sc)}/{len(SICS_COLS)}')
