"""
Los 12 perfiles del club y qué parte de cada uno se puede medir con datos.

    python3 analysis/gen_perfiles.py
    → analysis/Perfiles_y_cobertura.xlsx

Es la versión por PERFIL de lo que CLAUDE.md §4.10 y §4.13 calculaban por puesto.
Hace falta porque un perfil es un vector de pesos distinto sobre los mismos
criterios (§3.4): dos perfiles del mismo puesto tienen cobertura ponderada
distinta, y el peso huérfano —el que cae en criterios que ninguna fuente mide—
puede ser muy distinto entre ellos.

Hojas:
  Resumen            los 12 perfiles, su cobertura ponderada por proveedor
  Pesos              los 12 vectores, criterio por criterio, lado a lado
  Peso huérfano      qué criterio sin dato se lleva cuánto peso, por perfil
  Distinción         si la diferencia entre perfiles sobrevive a los datos

LOS PESOS NO CAMBIAN EL MAPEO. La fidelidad de cada criterio sale de
metricas_por_criterio.py y es la misma para todos los perfiles: lo único que
cambia es cuánto pesa cada criterio dentro del score.
"""
import sys

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, 'analysis')

from catalogo import CATALOGO, PERFILES, PERFILES_POR_PUESTO, PESOS  # noqa: E402
from metricas_por_criterio import M                                  # noqa: E402

OUT = 'analysis/Perfiles_y_cobertura.xlsx'
FUENTE = 'data/260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx'
ORDEN = ['Arquero', 'Central', 'Lateral', 'Mediocentro',
         '2 altura', '3 altura', 'Extremo', 'Delantero']

NOMBRE = {cid: txt for _, cid, txt in CATALOGO}
ORDEN_PERFILES = [pid for pos in ORDEN for pid in PERFILES_POR_PUESTO[pos]]

# ---------------------------------------------------------------- estilo
HEAD = PatternFill('solid', fgColor='1F3864')
SUB = PatternFill('solid', fgColor='D9E2F3')
GRIS = PatternFill('solid', fgColor='F2F2F2')
VERDE = PatternFill('solid', fgColor='C6E0B4')
AMBAR = PatternFill('solid', fgColor='FFE699')
ROJO = PatternFill('solid', fgColor='F8CBAD')
THIN = Border(*[Side('thin', color='BFBFBF')] * 4)
TOP = Alignment(vertical='top', wrap_text=True)
CENTRO = Alignment(horizontal='center', vertical='center')

wb = openpyxl.Workbook()
wb.remove(wb.active)


def cabecera(ws, titulo, sub, cols, anchos, fila=4, congelar=None):
    ws['A1'] = titulo
    ws['A1'].font = Font(bold=True, size=14, color='1F3864')
    ws['A2'] = sub
    ws['A2'].font = Font(size=10, italic=True, color='555555')
    for j, (h, w) in enumerate(zip(cols, anchos), 1):
        c = ws.cell(fila, j, h)
        c.fill = HEAD
        c.font = Font(bold=True, color='FFFFFF', size=9)
        c.alignment = Alignment(vertical='center', wrap_text=True)
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.row_dimensions[fila].height = 34
    if congelar:
        ws.freeze_panes = congelar


def reparto(pesos, campo):
    """Reparte el 100 % del perfil entre mide / aproxima / no mide."""
    d = {'mide': 0.0, 'aproxima': 0.0, 'no mide': 0.0}
    for cid, w in pesos.items():
        d[M[cid][campo]] += w
    return d


def pct(x):
    return round(x * 100)


# ================================================================ Resumen
ws = wb.create_sheet('Resumen')
COLS = ['Puesto', 'Perfil', 'Rótulo en el Excel del club', 'Criterios',
        'SICS\nmide', 'SICS\naproxima', 'SICS\nSIN DATO',
        'WY\nmide', 'WY\naproxima', 'WY\nSIN DATO',
        'Lectura']
cabecera(ws, 'LOS 12 PERFILES DEL CLUB · CUÁNTO DE CADA UNO SE PUEDE MEDIR',
         f'Fuente: {FUENTE}, hoja 1.Criterios. Reparto del 100 % del peso del '
         'perfil entre criterios que la fuente mide, aproxima o no mide. '
         'Fidelidad: analysis/metricas_por_criterio.py.',
         COLS, [12, 22, 30, 9, 8, 10, 10, 8, 10, 10, 58], congelar='D5')

f = 5
for pos in ORDEN:
    for pid in PERFILES_POR_PUESTO[pos]:
        e = PERFILES[pid]
        s, w = reparto(e['pesos'], 'fid_sics'), reparto(e['pesos'], 'fid_wy')
        solo = len(PERFILES_POR_PUESTO[pos]) == 1
        if pct(s['no mide']) >= 40:
            lectura = ('Más del 40 % del perfil no lo mide ninguna fuente de eventos. '
                       'No es evaluable con datos sin tracking.')
        elif pct(s['no mide']) >= 25:
            lectura = 'Un cuarto del perfil o más queda fuera del score.'
        elif solo:
            lectura = 'Perfil único del puesto: el ranking por defecto es este.'
        else:
            lectura = 'Cobertura sana.'
        fila = [pos, e['nombre'], e['rotulo_archivo'], len(e['pesos']),
                pct(s['mide']), pct(s['aproxima']), pct(s['no mide']),
                pct(w['mide']), pct(w['aproxima']), pct(w['no mide']), lectura]
        for j, v in enumerate(fila, 1):
            c = ws.cell(f, j, v)
            c.border = THIN
            c.alignment = TOP if j in (1, 2, 3, 11) else CENTRO
            if j in (5, 8):
                c.fill = VERDE
            elif j in (6, 9):
                c.fill = AMBAR
            elif j in (7, 10):
                c.fill = ROJO
            if solo:
                c.font = Font(italic=True)
        f += 1

ws.cell(f + 1, 1, 'Los puestos en cursiva tienen un solo perfil: decisión del club, '
                  'no un pendiente.').font = Font(size=9, italic=True, color='555555')
ws.cell(f + 2, 1, 'El ranking por defecto de cada puesto es la media simple de sus '
                  'perfiles (§5.19), y su cobertura es la media de estas '
                  'filas.').font = Font(size=9, italic=True, color='555555')

# ================================================================ Pesos
ws = wb.create_sheet('Pesos')
COLS = ['Puesto', 'ID', 'Criterio', 'SICS', 'Wyscout',
        'Por defecto\n(media)'] + [PERFILES[p]['nombre'] for p in ORDEN_PERFILES]
ANCH = [12, 9, 52, 11, 11, 11] + [15] * len(ORDEN_PERFILES)
cabecera(ws, 'LOS 12 VECTORES DE PESO, CRITERIO POR CRITERIO',
         'Un perfil solo cambia cuánto pesa cada criterio: la lista de criterios y '
         'su orden son los mismos dentro de un puesto. Cada columna de perfil suma '
         '1.00. "Por defecto" es la media simple de los perfiles de ese puesto.',
         COLS, ANCH, congelar='D5')

f = 5
for pos in ORDEN:
    for _, cid, txt in [c for c in CATALOGO if c[0] == pos]:
        e = M[cid]
        fila = [pos, cid, txt, e['fid_sics'], e['fid_wy'], PESOS[cid]]
        for pid in ORDEN_PERFILES:
            fila.append(PERFILES[pid]['pesos'].get(cid, ''))
        for j, v in enumerate(fila, 1):
            c = ws.cell(f, j, v)
            c.border = THIN
            c.alignment = TOP if j == 3 else CENTRO
            if j >= 6 and isinstance(v, float):
                c.number_format = '0%'
            if j == 4:
                c.fill = {'mide': VERDE, 'aproxima': AMBAR, 'no mide': ROJO}[v]
            if j == 5:
                c.fill = {'mide': VERDE, 'aproxima': AMBAR, 'no mide': ROJO}[v]
            if e['fid_sics'] == 'no mide' and j >= 6:
                c.font = Font(color='C00000', bold=True)
        f += 1
    f += 1

# ================================================================ Peso huérfano
ws = wb.create_sheet('Peso huerfano')
COLS = ['Perfil', 'Huérfano\nSICS', 'ID', 'Criterio que no mide nadie', 'Peso',
        'Cuánto del huérfano', 'Si se renormalizara,\nel que más gana']
cabecera(ws, 'EL PESO HUÉRFANO, PERFIL POR PERFIL',
         'Peso que el club puso sobre criterios que ninguna fuente de eventos mide '
         '(fidelidad SICS). Regla vigente (§5.18): NO se renormaliza; el score se '
         'calcula sobre la cobertura real y se reporta junto a ella. La última '
         'columna es lo que pasaría si se renormalizara, para poder enseñárselo al club.',
         COLS, [24, 11, 9, 56, 9, 15, 52], congelar='C5')

f = 5
for pid in ORDEN_PERFILES:
    e = PERFILES[pid]
    huerf = sorted(((w, cid) for cid, w in e['pesos'].items()
                    if M[cid]['fid_sics'] == 'no mide'), reverse=True)
    tot = sum(w for w, _ in huerf)
    medidos = [(cid, w) for cid, w in e['pesos'].items()
               if M[cid]['fid_sics'] != 'no mide']
    if medidos and tot > 0:
        cid_g, w_g = max(medidos, key=lambda x: x[1])
        gana = (f'{NOMBRE[cid_g][:40]}: {pct(w_g)} % → {pct(w_g / (1 - tot))} %')
    else:
        gana = '—'
    if not huerf:
        ws.cell(f, 1, e['nombre']).border = THIN
        ws.cell(f, 2, 0).border = THIN
        ws.cell(f, 4, 'ninguno: todo su peso cae en criterios con dato').font = \
            Font(italic=True, color='555555')
        f += 1
        continue
    ini = f
    for w, cid in huerf:
        fila = [e['nombre'] if f == ini else '', pct(tot) / 100 if f == ini else '',
                cid, NOMBRE[cid], w, w / tot, gana if f == ini else '']
        for j, v in enumerate(fila, 1):
            c = ws.cell(f, j, v)
            c.border = THIN
            c.alignment = TOP if j in (1, 4, 7) else CENTRO
            if j in (2, 5, 6) and isinstance(v, float):
                c.number_format = '0%'
            if j == 2 and isinstance(v, float):
                c.font = Font(bold=True)
                c.fill = ROJO if v >= 0.4 else (AMBAR if v >= 0.25 else GRIS)
        f += 1
    f += 1

# ================================================================ Distinción
ws = wb.create_sheet('Distincion')
COLS = ['Puesto', 'Perfil A', 'Perfil B', 'Distancia\ncatálogo completo',
        'Distancia\nsolo lo medible', '¿Sobrevive\na los datos?',
        'Los criterios que más los separan']
cabecera(ws, '¿LA DISTINCIÓN ENTRE PERFILES SOBREVIVE A LOS DATOS?',
         'Distancia = mitad de la suma de diferencias absolutas entre los dos '
         'vectores de peso (0 % = perfiles idénticos, 100 % = sin criterios en '
         'común). La segunda columna repite el cálculo tras quitar los criterios '
         'que SICS no mide y renormalizar. Si baja mucho, el perfil está definido '
         'por lo que no se puede medir.',
         COLS, [12, 24, 24, 15, 15, 16, 74], congelar='D5')


def tvd(a, b):
    return 0.5 * sum(abs(a[k] - b[k]) for k in a)


f = 5
for pos in ORDEN:
    pids = PERFILES_POR_PUESTO[pos]
    if len(pids) < 2:
        continue
    a, b = (PERFILES[p]['pesos'] for p in pids)
    med = [c for c in a if M[c]['fid_sics'] != 'no mide']
    ra = {c: a[c] / sum(a[x] for x in med) for c in med}
    rb = {c: b[c] / sum(b[x] for x in med) for c in med}
    d_full, d_med = tvd(a, b), tvd(ra, rb)
    caida = d_full - d_med
    veredicto = ('NO — se diluye' if caida > 0.04 else
                 'Sí, intacta' if caida > -0.04 else 'Sí, y se acentúa')
    dif = sorted(((abs(a[c] - b[c]), c) for c in a), reverse=True)[:3]
    detalle = ' · '.join(
        f'{c} {pct(a[c])}→{pct(b[c])} % {NOMBRE[c][:28]}'
        + (' [SIN DATO]' if M[c]['fid_sics'] == 'no mide' else '')
        for _, c in dif)
    fila = [pos, PERFILES[pids[0]]['nombre'], PERFILES[pids[1]]['nombre'],
            d_full, d_med, veredicto, detalle]
    for j, v in enumerate(fila, 1):
        c = ws.cell(f, j, v)
        c.border = THIN
        c.alignment = TOP if j in (2, 3, 7) else CENTRO
        if j in (4, 5):
            c.number_format = '0%'
        if j == 6:
            c.fill = ROJO if v.startswith('NO') else VERDE
            c.font = Font(bold=True)
    f += 1

ws.cell(f + 1, 1,
        'Los puestos con un solo perfil no aparecen: no hay nada que comparar.'
        ).font = Font(size=9, italic=True, color='555555')

# ================================================================ verificación
err = []
for pid, e in PERFILES.items():
    if abs(sum(e['pesos'].values()) - 1.0) > 1e-9:
        err.append(f'{pid}: no suma 1.00')
    if set(e['pesos']) != {c for p, c, _ in CATALOGO if p == e['puesto']}:
        err.append(f'{pid}: sus criterios no son los de {e["puesto"]}')
    if any(c not in M for c in e['pesos']):
        err.append(f'{pid}: hay criterios sin fidelidad definida')
for pos in ORDEN:
    cat = [c for p, c, _ in CATALOGO if p == pos]
    if abs(sum(PESOS[c] for c in cat) - 1.0) > 1e-6:
        err.append(f'{pos}: los pesos por defecto no suman 1.00')
if err:
    print('VERIFICACIÓN FALLIDA:')
    for e in err:
        print('  ·', e)
    sys.exit(1)

wb.save(OUT)
print(f'guardado: {OUT}')
print(f'  {len(PERFILES)} perfiles · 8 puestos · {len(CATALOGO)} criterios')
for pid in ORDEN_PERFILES:
    s = reparto(PERFILES[pid]['pesos'], 'fid_sics')
    print(f'  {PERFILES[pid]["nombre"]:26s} SICS sin dato {pct(s["no mide"]):3d} %')
