"""
Valida `metricas_por_criterio.py` contra los archivos reales y genera
analysis/Metricas_por_criterio.xlsx

Validación (falla ruidosamente si algo no cuadra):
  · toda métrica de Wyscout debe ser una columna real del export
  · toda métrica de SICS debe ser una columna real del CSV
  · todo 'ev:' debe ser un tipo de evento real del JSON
  · todo 'tag:' debe ser una etiqueta real del JSON
  · los 91 criterios del catálogo deben estar definidos

Correr desde la raíz del repo:  python3 analysis/gen_metricas.py
"""
import collections
import csv
import json
import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, 'analysis')
from metricas_por_criterio import M, PARES_WY          # noqa: E402
from catalogo import CATALOGO                        # noqa: E402

D = 'data/'
OUT = 'analysis/Metricas_por_criterio.xlsx'

# ---------------- inventario real ----------------
hdr_wy = [c for c in list(openpyxl.load_workbook(
    D + 'Player stats A. Londoño - Wyscout.xlsx', data_only=True).worksheets[0]
    .iter_rows(values_only=True))[0] if c]
WY_REAL = set()
for h in hdr_wy:
    h = h.strip()
    if h in PARES_WY:
        WY_REAL.update(PARES_WY[h])
    else:
        WY_REAL.add(h)
CSV_REAL = set(list(csv.reader(open(D + 'SICS.tv-players J24.csv', encoding='utf-8')))[0])
dj = json.load(open(D + 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json', encoding='utf-8'))
EV_REAL = {' '.join(e['event']['description'].split()) for e in dj['event']}
TAG_REAL = {t['description'] for e in dj['event'] for t in e.get('tag', [])}

# ---------------- validación ----------------
errores = []
for cid, e in M.items():
    for m in e['wy']:
        if m not in WY_REAL:
            errores.append(f'{cid} · Wyscout · columna inexistente: {m!r}')
    for m in e['csv']:
        if m not in CSV_REAL:
            errores.append(f'{cid} · SICS-CSV · columna inexistente: {m!r}')
    for m in e['json']:
        if m.startswith('ev:') and m[3:] not in EV_REAL:
            errores.append(f'{cid} · JSON · evento inexistente: {m[3:]!r}')
        elif m.startswith('tag:') and m[4:] not in TAG_REAL:
            errores.append(f'{cid} · JSON · tag inexistente: {m[4:]!r}')
        elif not m.startswith(('ev:', 'tag:', 'deriv:')):
            errores.append(f'{cid} · JSON · prefijo desconocido: {m!r}')
ids_cat = [c for _, c, _ in CATALOGO]
faltan = [c for c in ids_cat if c not in M]
sobran = [c for c in M if c not in ids_cat]
if faltan:
    errores.append(f'criterios del catálogo sin definir: {faltan}')
if sobran:
    errores.append(f'criterios definidos que no están en el catálogo: {sobran}')

if errores:
    print('VALIDACIÓN FALLIDA:')
    for e in errores:
        print('  ·', e)
    sys.exit(1)
print(f'validación OK · {len(M)} criterios · '
      f'{sum(len(e["wy"]) for e in M.values())} métricas Wyscout · '
      f'{sum(len(e["csv"]) for e in M.values())} métricas SICS-CSV · '
      f'{sum(len(e["json"]) for e in M.values())} referencias JSON')

# ---------------- comparación con el mapeo del club ----------------
src = openpyxl.load_workbook(D + 'Datos_Scouting_Wyscout-SICS.xlsx', data_only=True)
club = collections.defaultdict(lambda: collections.defaultdict(list))
for r in src['Correspondencias DB'].iter_rows(min_row=2, values_only=True):
    if r[0]:
        club[r[0]][r[2]].append(r[3])

# ---------------- Excel ----------------
HEAD = PatternFill('solid', fgColor='1F4E79')
TITLE = PatternFill('solid', fgColor='BDD7EE')
FID = {'mide': PatternFill('solid', fgColor='C6EFCE'),
       'aproxima': PatternFill('solid', fgColor='FFEB9C'),
       'no mide': PatternFill('solid', fgColor='FFC7CE')}
HDR = ['#', 'ID', 'Criterio (texto del PDF)',
       'WYSCOUT — columnas del export', 'WY',
       'SICS — columnas del CSV', 'SICS',
       'SICS — eventing (eventos, tags y derivaciones)',
       'Cómo se calcula (KPI)', 'Nota', 'vs. mapeo del club']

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
    o['A2'] = ('Definición propia, construida desde el inventario de columnas de cada fuente. '
               'Todas las métricas listadas están verificadas contra los archivos reales.')
    o['A2'].font = Font(italic=True, size=9)
    for j, h in enumerate(HDR, 1):
        c = o.cell(4, j, h)
        c.fill = HEAD
        c.font = Font(bold=True, color='FFFFFF', size=9)
        c.alignment = Alignment(wrap_text=True, vertical='center')
    row, st = 5, collections.Counter()
    for n, (cid, texto) in enumerate(items, 1):
        e = M[cid]
        st[e['fid_wy']] += 1
        st['S_' + e['fid_sics']] += 1
        # diferencias con el mapeo del club
        difs = []
        cl_wy = set(club[cid]['Wyscout'])
        cl_sc = set(club[cid]['SICS'])
        if not cl_wy and not cl_sc:
            difs.append('el club no mapeaba este criterio')
        if e['fid_wy'] == 'no mide' and cl_wy:
            difs.append('el club daba Wyscout por válido')
        if e['fid_sics'] == 'no mide' and cl_sc:
            difs.append('el club daba SICS por válido')
        nuevas = [m for m in e['csv'] if not any(
            m.lower()[:6] in str(x).lower() for x in cl_sc)]
        if len(nuevas) >= 3:
            difs.append(f'añade columnas SICS que el club no usaba ({len(nuevas)})')
        vals = [n, cid, texto,
                '\n'.join('· ' + m for m in e['wy']) or '— sin métricas —', e['fid_wy'],
                '\n'.join('· ' + m for m in e['csv']) or '— sin métricas —', e['fid_sics'],
                '\n'.join('· ' + m for m in e['json']) or '—',
                e['kpi'], e['nota'] or '—', ' · '.join(difs) or 'coincide']
        for j, v in enumerate(vals, 1):
            c = o.cell(row, j, v)
            c.alignment = Alignment(wrap_text=True, vertical='top')
            c.font = Font(size=9)
            if j in (5, 7):
                c.fill = FID[v]
                c.font = Font(size=9, bold=True)
            if j == 10 and v.startswith(('CORRECCIÓN', 'ATENCIÓN')):
                c.font = Font(size=9, bold=True, color='9C0006')
        row += 1
    for j, wd in enumerate([4, 9, 38, 34, 11, 36, 11, 38, 40, 52, 26], 1):
        o.column_dimensions[get_column_letter(j)].width = wd
    o.freeze_panes = 'C5'
    resumen.append((pos, len(items), st))

res['A1'] = 'MÉTRICAS POR CRITERIO — DEFINICIÓN PROPIA'
res['A1'].font = Font(bold=True, size=15)
intro = [
    '',
    'Qué es: para cada uno de los 91 criterios de 260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx, las métricas de cada fuente que lo miden.',
    '',
    'Cómo se construyó: partiendo del TEXTO del criterio y del inventario real de columnas de cada fuente',
    '(72 de Wyscout, 142 del CSV de SICS, 46 eventos y 171 tags del JSON). No es una traducción del mapeo',
    'del club: se hizo de forma independiente y luego se comparó — la última columna de cada hoja dice si',
    'coincide o en qué se aparta, y la columna Nota explica por qué.',
    '',
    'Todas las métricas listadas están VERIFICADAS: el generador falla si alguna no existe en los archivos.',
    '',
    'Fidelidad, por fuente:',
    '   mide      = las métricas calculan lo que el criterio describe',
    '   aproxima  = se acercan, pero el criterio incluye algo que no capturan',
    '   no mide   = con lo disponible en esa fuente no se puede calcular el criterio',
    '',
    'En la columna del eventing:  ev: = evento real · tag: = etiqueta real · deriv: = cálculo propio a programar',
    '',
]
for i, t in enumerate(intro, 2):
    res.cell(i, 1, t).font = Font(size=10)
r0 = len(intro) + 2
cols = ['Puesto', 'Criterios', 'WY mide', 'WY aproxima', 'WY no mide',
        'SICS mide', 'SICS aproxima', 'SICS no mide']
for j, h in enumerate(cols, 1):
    c = res.cell(r0, j, h)
    c.fill = HEAD
    c.font = Font(bold=True, color='FFFFFF', size=10)
    c.alignment = Alignment(wrap_text=True, horizontal='center')
tot = collections.Counter()
for i, (pos, n, st) in enumerate(resumen, 1):
    vals = ([pos, n] + [st[k] for k in ('mide', 'aproxima', 'no mide')]
            + [st['S_' + k] for k in ('mide', 'aproxima', 'no mide')])
    for j, v in enumerate(vals, 1):
        c = res.cell(r0 + i, j, v)
        c.font = Font(size=10)
        c.alignment = Alignment(horizontal='center' if j > 1 else 'left')
    for k in ('mide', 'aproxima', 'no mide'):
        tot[k] += st[k]
        tot['S_' + k] += st['S_' + k]
rt = r0 + len(resumen) + 1
vals = (['TOTAL', 92] + [tot[k] for k in ('mide', 'aproxima', 'no mide')]
        + [tot['S_' + k] for k in ('mide', 'aproxima', 'no mide')])
for j, v in enumerate(vals, 1):
    c = res.cell(rt, j, v)
    c.font = Font(bold=True, size=10)
    c.fill = TITLE
    c.alignment = Alignment(horizontal='center' if j > 1 else 'left')
for j, wd in enumerate([16, 10, 11, 14, 12, 11, 14, 12], 1):
    res.column_dimensions[get_column_letter(j)].width = wd

# diferencias destacadas
dif = [
    '', 'DÓNDE ESTA DEFINICIÓN SE APARTA DEL MAPEO DEL CLUB', '',
    'Métricas que el mapeo citaba y NO EXISTEN en el export:',
    '  · Wyscout: "Toques en área" (la columna se llama Toques en el área de penalti), "Pérdidas",',
    '    "Recuperaciones" y "Fueras de juego" (los nombres reales son otros), "Duelos defensivos en',
    '    campo propio" (no existe: no hay desglose por zona).',
    '  · SICS: "Despejes". No está en el CSV ni en el eventing. Afecta a GK_001, CB_001, CB_002,',
    '    CB_006, FB_004, FB_008 y CB_011.',
    '',
    'Métricas que existen pero NO MIDEN el criterio:',
    '  · "Tiro exterior" y "remate dentro del área" mapeados a `Tiros` de Wyscout: esa columna es el',
    '    total y no separa por zona. Afecta a DM_006, SH_007, SH_008, TH_005 y TH_006.',
    '  · "Remate de cabeza" (ST_007) mapeado a `Tiros`/`Goles` de Wyscout: no identifican la cabeza.',
    '  · ABP ofensivo y defensivo mapeados a duelos aéreos de Wyscout: no permiten aislar el balón',
    '    parado del juego abierto. Afecta a CB_010, CB_011 y FB_010.',
    '',
    'Columnas reales que el mapeo NO USABA y que miden mejor el criterio:',
    '  · `Claims` (SICS) — el mapeo decía "no existen claims consistentes" y mandaba GK_002 a vídeo.',
    '    Existe, y el eventing además trae el evento GK Claim y el tag High Claim.',
    '  · `Set Pieces: Corner / Central Free Kick / Lateral Free Kick` y sus equivalentes concedidos',
    '    (SICS) — resuelven los tres criterios de ABP.',
    '  · `no-penalty xG` y `open-play xG` (SICS) — sin ellos, un penaltista parece mejor finalizador',
    '    de lo que es. Afecta a ST_006.',
    '  · `Killer Passes Received` (SICS) — mejor señal de recepción entre líneas que el total de pases',
    '    recibidos. Afecta a SH_004 y TH_001.',
    '  · `Second assists` (Wyscout) y `Third Passes` (SICS) — el pase previo a la asistencia. TH_008.',
    '  · `Suffered Dribbling` (SICS) — mide "ser superado", que es el núcleo de FB_005 y WG_011.',
    '  · `Cut Back` (SICS) — tipología de centro para FB_012 y WG_006.',
    '',
    'Métricas que el mapeo recomendaba y NO SE DEBEN USAR:',
    '  · "presiones/90" en SH_001, TH_011, WG_009 y ST_009. El evento `Pressure` del JSON no tiene',
    '    jugador asignado en ninguno de sus 31 casos, así que no es atribuible. Estos criterios se',
    '    construyen sobre recuperaciones altas y la ventana temporal tras la pérdida.',
]
for i, t in enumerate(dif):
    res.cell(rt + 2 + i, 1, t).font = Font(size=10, bold=t.isupper() and len(t) > 3)
res.freeze_panes = 'A' + str(r0 + 1)

out.save(OUT)
print('guardado:', OUT)
print('WY  :', {k: tot[k] for k in ('mide', 'aproxima', 'no mide')})
print('SICS:', {k: tot['S_' + k] for k in ('mide', 'aproxima', 'no mide')})
