"""
Compara las DOS OPCIONES de mapeo criterio -> métricas que hay sobre la mesa:

  Opción A · CLUB   data/Datos_Scouting_Wyscout-SICS.xlsx  (hoja 'Correspondencias DB')
  Opción B · PROPIA analysis/metricas_por_criterio.py      (dict M)

Ninguna de las dos es fuente de verdad: esto es una comparación de alternativas,
no una auditoría de una contra la otra.

Para poder compararlas hay que ponerlas en el mismo idioma. El mapeo del club
cita las métricas por un nombre libre y en español (también las de SICS, que en
el CSV están en inglés); la definición propia usa el nombre real de la columna.
La traducción usa los diccionarios ya validados de gen_cobertura.py (WY, SC) y
los pares de encabezado combinado de Wyscout (PARES_WY).

Salida: analysis/Comparacion_mapeos.xlsx
Correr desde la raíz del repo:  python3 analysis/gen_comparacion.py
"""
import ast
import collections
import csv
import json
import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, 'analysis')
from metricas_por_criterio import M, PARES_WY          # noqa: E402
from catalogo import CATALOGO                          # noqa: E402

D = 'data/'
OUT = 'analysis/Comparacion_mapeos.xlsx'

# ---------------- diccionarios de traducción (reutilizados de gen_cobertura) ----------------
_tree = ast.parse(open('analysis/gen_cobertura.py', encoding='utf-8').read())
_G = {n.targets[0].id: ast.literal_eval(n.value) for n in _tree.body
      if isinstance(n, ast.Assign)
      and getattr(n.targets[0], 'id', None) in ('WY', 'SC', 'RETIRADOS', 'CONSOLIDA_EN')}
WY, SC, RETIRADOS, CONSOLIDA_EN = _G['WY'], _G['SC'], _G['RETIRADOS'], _G['CONSOLIDA_EN']

# citas del club que describen un grupo de columnas en vez de una sola
EXPANDE = {
    'Decisive Actions Positive + Negative':
        ['Decisive Actions Positive', 'Decisive Actions Negative'],
    'Early Cross / Late crosses / Cut Back (por tipo, no por zona)':
        ['Early Cross', 'Late crosses', 'Cut Back'],
    'Duels Won / Duels Lost in the Offensive Half':
        ['Duels Won', 'Duels Lost in the Offensive Half'],
    'Set Pieces Conceded: *':
        ['Set Pieces Conceded: Central Free Kick', 'Set Pieces Conceded: Lateral Free Kick',
         'Set Pieces Conceded: Direct Free Kick', 'Set Pieces Conceded: Corner',
         'Set Pieces Conceded: Penalty conceded', 'Set Pieces Conceded: Throw-in'],
    'Touches in the defensive/offensive half, offensive third, box, assist zone':
        ['Touches in the defensive half', 'Touches in the offensive half',
         'Touches in the offensive third', 'Touches in opposite box',
         'Touches in assist zone'],
    'Goals on Open Play started from Corner / FreeKick / Throw In':
        ['Goals on Open Play started from Direct FreeKick',
         'Goals on Open Play started from Central FreeKick',
         'Goals on Open Play started from Lateral FreeKick',
         'Goals on Open Play started from Corner',
         'Goals on Open Play started from Throw In'],
}

# ---------------- inventario real de columnas ----------------
hdr_wy = [c.strip() for c in list(openpyxl.load_workbook(
    D + 'Player stats A. Londoño - Wyscout.xlsx', data_only=True).worksheets[0]
    .iter_rows(values_only=True))[0] if c]
WY_REAL = set()
for h in hdr_wy:
    WY_REAL.update(PARES_WY[h] if h in PARES_WY else (h,))
CSV_REAL = set(list(csv.reader(open(D + 'SICS.tv-players J24.csv', encoding='utf-8')))[0])
dj = json.load(open(D + 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json', encoding='utf-8'))
EV_REAL = {' '.join(e['event']['description'].split()) for e in dj['event']}
TAG_REAL = {t['description'] for e in dj['event'] for t in e.get('tag', [])}
VOCAB = EV_REAL | TAG_REAL


def wy_atom(cita):
    """cita del club -> columnas atómicas reales de Wyscout ([] si no existe)"""
    v = WY.get(cita, cita)
    if v is None:
        return []
    out = []
    for p in v.split(' + '):
        p, seg = p.strip(), False
        if p.endswith('(2ª col)'):
            p, seg = p[:-len('(2ª col)')].strip(), True
        out.append(PARES_WY[p][1 if seg else 0] if p in PARES_WY else p)
    return out


def sc_atom(cita):
    """cita del club -> columnas reales del CSV de SICS ([] si no existe)"""
    v = SC.get(cita, cita)
    if v is None:
        return []
    return EXPANDE.get(v, [v])


# ---------------- carga de las dos opciones ----------------
ws = openpyxl.load_workbook(D + 'Datos_Scouting_Wyscout-SICS.xlsx',
                            data_only=True)['Correspondencias DB']
crudo = collections.defaultdict(lambda: collections.defaultdict(list))
for r in ws.iter_rows(min_row=2, values_only=True):
    if r[0]:
        crudo[r[0]][r[2]].append(r[3])

# alinear al catálogo del PDF: ST_010 se consolidó en ST_009; WG_005 y SH_011 se retiraron
club = collections.defaultdict(lambda: collections.defaultdict(list))
for cid, fuentes in crudo.items():
    destino = CONSOLIDA_EN.get(cid, cid)
    for f, ms in fuentes.items():
        club[destino][f].extend(ms)

# cobertura y fuente principal que el club declara en las hojas por puesto
src_wb = openpyxl.load_workbook(D + 'Datos_Scouting_Wyscout-SICS.xlsx', data_only=True)
club_meta = {}
for sh in list(src_wb.worksheets)[:-1]:
    rows = list(sh.iter_rows(values_only=True))
    h = next(k for k, r in enumerate(rows) if r and r[0] == 'ID')
    for r in rows[h + 1:]:
        if r and r[0]:
            d = dict(zip(rows[h], r))
            club_meta[r[0]] = (d.get('Cobertura') or '—', d.get('Fuente principal') or '—')

CAT = [(pos, cid, txt) for pos, cid, txt in CATALOGO]
POS_DE = {cid: pos for pos, cid, _ in CAT}
TXT_DE = {cid: txt for _, cid, txt in CAT}

# ---------------- comparación por criterio ----------------
filas = []
det_wy, det_sc = [], []
huerf = []          # métricas del club que no existen en el export
for pos, cid, txt in CAT:
    c = club.get(cid, {})
    sin_club = cid not in club

    cw_cita = c.get('Wyscout', [])
    cs_cita = c.get('SICS', [])
    cj_cita = c.get('JSON Eventing', [])

    cw = {a for m in cw_cita for a in wy_atom(m)}
    cs = {a for m in cs_cita for a in sc_atom(m)}
    for m in cw_cita:
        if not wy_atom(m):
            huerf.append((cid, 'Wyscout', m, 'el mapeo la cita, no existe en el export'))
    for m in cs_cita:
        if not sc_atom(m):
            huerf.append((cid, 'SICS', m, 'el mapeo la cita, no existe en el CSV'))
    for a in cw - WY_REAL:
        huerf.append((cid, 'Wyscout', a, 'resuelve a una columna que no está en el export'))
    for a in cs - CSV_REAL:
        huerf.append((cid, 'SICS', a, 'resuelve a una columna que no está en el CSV'))

    pw = set(M[cid]['wy'])
    ps = set(M[cid]['csv'])

    # eventing: solo lo que resuelve a evento/tag real del JSON
    cj = {m for m in cj_cita if m in VOCAB}
    cj_desc = [m for m in cj_cita if m not in VOCAB]
    pj = {m.split(':', 1)[1] for m in M[cid]['json'] if m.startswith(('ev:', 'tag:'))}
    pj_der = [m for m in M[cid]['json'] if m.startswith('deriv:')]

    for etq, cc, pp, det in (('Wyscout', cw, pw, det_wy), ('SICS', cs, ps, det_sc)):
        for m in sorted(cc | pp):
            det.append((pos, cid, TXT_DE[cid], m,
                        'sí' if m in cc else '—', 'sí' if m in pp else '—',
                        'ambas' if m in cc and m in pp
                        else ('solo club' if m in cc else 'solo propia')))

    # el club marca parte de sus métricas como acompañamiento, no como medición
    ctx = sum(1 for m in cw_cita + cs_cita if 'como contexto' in m.lower())
    cob, fte = club_meta.get(CONSOLIDA_EN.get(cid, cid), club_meta.get(cid, ('—', '—')))

    tot = len(cw | pw) + len(cs | ps)
    com = len(cw & pw) + len(cs & ps)
    filas.append(dict(
        pos=pos, cid=cid, txt=txt, sin_club=sin_club, ctx=ctx, cob=cob, fte=fte,
        cw=sorted(cw), pw=sorted(pw), sc=sorted(cs), ps=sorted(ps),
        wy_com=sorted(cw & pw), wy_sc=sorted(cw - pw), wy_sp=sorted(pw - cw),
        sc_com=sorted(cs & ps), sc_sc=sorted(cs - ps), sc_sp=sorted(ps - cs),
        cj=sorted(cj), pj=sorted(pj), cj_desc=cj_desc, pj_der=pj_der,
        j_com=sorted(cj & pj), j_sc=sorted(cj - pj), j_sp=sorted(pj - cj),
        solap=(com / tot * 100) if tot else 0.0))

# ---------------- Excel ----------------
HEAD = PatternFill('solid', fgColor='1F4E79')
TITLE = PatternFill('solid', fgColor='BDD7EE')
F_AMBAS = PatternFill('solid', fgColor='C6EFCE')
F_CLUB = PatternFill('solid', fgColor='FFEB9C')
F_PROP = PatternFill('solid', fgColor='DDEBF7')
F_ALERTA = PatternFill('solid', fgColor='FFC7CE')
WRAP = Alignment(vertical='top', wrap_text=True)
TOP = Alignment(vertical='top')


def cabecera(o, hdr, fila=1):
    for i, h in enumerate(hdr, 1):
        c = o.cell(fila, i, h)
        c.font = Font(bold=True, color='FFFFFF')
        c.fill = HEAD
        c.alignment = Alignment(vertical='center', wrap_text=True)
    o.freeze_panes = o.cell(fila + 1, 4)


def lista(v):
    return '\n'.join('· ' + x for x in v) if v else '—'


out = openpyxl.Workbook()

# ---- Resumen ----
res = out.active
res.title = 'Resumen'
res['A1'] = 'COMPARACIÓN DE DOS OPCIONES DE MAPEO CRITERIO → MÉTRICAS'
res['A1'].font = Font(bold=True, size=14)
res['A2'] = ('Opción A · CLUB: Datos_Scouting_Wyscout-SICS.xlsx, hoja "Correspondencias DB".   '
             'Opción B · PROPIA: analysis/metricas_por_criterio.py.')
res['A3'] = ('Ninguna de las dos es fuente de verdad. Las métricas del club se tradujeron a '
             'nombre real de columna para poder compararlas; las de la opción propia ya lo son.')
res['A4'] = ('Universo: los 91 criterios de 260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx. El eventing se compara aparte y de forma más '
             'gruesa: el mapeo del club lo cita en texto libre.')
for r in (2, 3, 4):
    res.cell(r, 1).alignment = Alignment(wrap_text=True, vertical='top')
    res.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)

r = 6
tot_cw = sum(len(f['cw']) for f in filas)
tot_pw = sum(len(f['pw']) for f in filas)
tot_cs = sum(len(f['sc']) for f in filas)
tot_ps = sum(len(f['ps']) for f in filas)

# una métrica "solo del club" puede estar reasignada a otro criterio, o no usarse en absoluto
UNIV_P = {'wy': {m for f in filas for m in f['pw']},
          'sc': {m for f in filas for m in f['ps']}}
reasig, abandon, abandon_col = {}, {}, {}
for k, kd in (('wy', 'wy_sc'), ('sc', 'sc_sc')):
    inst = [m for f in filas for m in f[kd]]
    reasig[k] = sum(1 for m in inst if m in UNIV_P[k])
    abandon[k] = sum(1 for m in inst if m not in UNIV_P[k])
    abandon_col[k] = sorted({m for m in inst if m not in UNIV_P[k]})
bloques = [
    ('VOLUMEN DE MÉTRICAS ASIGNADAS', [
        ('Wyscout · referencias totales', tot_cw, tot_pw),
        ('Wyscout · columnas distintas usadas',
         len({m for f in filas for m in f['cw']}), len({m for f in filas for m in f['pw']})),
        ('SICS · referencias totales', tot_cs, tot_ps),
        ('SICS · columnas distintas usadas',
         len({m for f in filas for m in f['sc']}), len({m for f in filas for m in f['ps']})),
        ('Criterios con al menos una métrica Wyscout',
         sum(1 for f in filas if f['cw']), sum(1 for f in filas if f['pw'])),
        ('Criterios con al menos una métrica SICS',
         sum(1 for f in filas if f['sc']), sum(1 for f in filas if f['ps'])),
    ]),
    ('SOLAPAMIENTO (columnas que las dos opciones asignan al mismo criterio)', [
        ('Wyscout · en ambas', sum(len(f['wy_com']) for f in filas), None),
        ('Wyscout · solo club', sum(len(f['wy_sc']) for f in filas), None),
        ('Wyscout · solo propia', sum(len(f['wy_sp']) for f in filas), None),
        ('SICS · en ambas', sum(len(f['sc_com']) for f in filas), None),
        ('SICS · solo club', sum(len(f['sc_sc']) for f in filas), None),
        ('SICS · solo propia', sum(len(f['sc_sp']) for f in filas), None),
    ]),
    ('QUÉ PASA CON LAS MÉTRICAS QUE SOLO ESTÁN EN EL CLUB', [
        ('Wyscout · la propia las usa, pero en otro criterio', reasig['wy'], None),
        ('Wyscout · la propia no las usa en ningún criterio', abandon['wy'], None),
        ('SICS · la propia las usa, pero en otro criterio', reasig['sc'], None),
        ('SICS · la propia no las usa en ningún criterio', abandon['sc'], None),
        ('Citas del club marcadas "como contexto" (acompañan, no miden)',
         sum(f['ctx'] for f in filas), None),
    ]),
    ('CRITERIOS POR GRADO DE COINCIDENCIA', [
        ('Idénticos (mismo conjunto de columnas, y no vacío)',
         sum(1 for f in filas if not f['wy_sc'] and not f['wy_sp']
             and not f['sc_sc'] and not f['sc_sp']
             and (f['cw'] or f['sc'])), None),
        ('Coincidencia alta (≥ 60 % de solapamiento)',
         sum(1 for f in filas if f['solap'] >= 60), None),
        ('Coincidencia media (30–60 %)',
         sum(1 for f in filas if 30 <= f['solap'] < 60), None),
        ('Coincidencia baja (< 30 %)',
         sum(1 for f in filas if f['solap'] < 30), None),
        ('Sin equivalente en el mapeo del club',
         sum(1 for f in filas if f['sin_club']), None),
    ]),
]
for titulo, items in bloques:
    c = res.cell(r, 1, titulo)
    c.font = Font(bold=True)
    c.fill = TITLE
    res.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
    r += 1
    if items and items[0][2] is not None:
        for i, h in enumerate(['', 'CLUB', 'PROPIA'], 1):
            hc = res.cell(r, i, h)
            hc.font = Font(bold=True)
        r += 1
    for etq, a, b in items:
        res.cell(r, 1, etq)
        res.cell(r, 2, a)
        if b is not None:
            res.cell(r, 3, b)
        r += 1
    r += 1

res.cell(r, 1, 'POR PUESTO').font = Font(bold=True)
res.cell(r, 1).fill = TITLE
res.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
r += 1
for i, h in enumerate(['Puesto', 'Criterios', 'WY club', 'WY propia', 'WY en ambas',
                       'SICS club', 'SICS propia', 'SICS en ambas', 'Solapamiento medio'], 1):
    hc = res.cell(r, i, h)
    hc.font = Font(bold=True)
r += 1
for pos in dict.fromkeys(p for p, _, _ in CAT):
    fs = [f for f in filas if f['pos'] == pos]
    vals = [pos, len(fs),
            sum(len(f['cw']) for f in fs), sum(len(f['pw']) for f in fs),
            sum(len(f['wy_com']) for f in fs),
            sum(len(f['sc']) for f in fs), sum(len(f['ps']) for f in fs),
            sum(len(f['sc_com']) for f in fs),
            round(sum(f['solap'] for f in fs) / len(fs), 1)]
    for i, v in enumerate(vals, 1):
        res.cell(r, i, v)
    r += 1
for col, w in zip('ABCDEFGHI', (52, 12, 12, 12, 13, 12, 12, 13, 18)):
    res.column_dimensions[col].width = w

# ---- Por criterio ----
o = out.create_sheet('Por criterio')
HDR = ['Puesto', 'ID', 'Criterio (texto del PDF)',
       'WYSCOUT · club', 'WYSCOUT · propia', 'WY en ambas', 'WY solo club', 'WY solo propia',
       'SICS · club', 'SICS · propia', 'SICS en ambas', 'SICS solo club', 'SICS solo propia',
       'Solapamiento %', 'Lectura',
       'Club: cobertura', 'Club: fuente principal', 'Club: citas "como contexto"']
cabecera(o, HDR)
for i, f in enumerate(filas, 2):
    lectura = ('el mapeo del club no incluía este criterio' if f['sin_club']
               else 'los dos lo dejan vacío' if not (f['cw'] or f['sc'] or f['pw'] or f['ps'])
               else 'idéntico' if not (f['wy_sc'] or f['wy_sp'] or f['sc_sc'] or f['sc_sp'])
               else 'la propia añade métricas' if not (f['wy_sc'] or f['sc_sc'])
               else 'la propia lo deja sin métricas' if not (f['pw'] or f['ps'])
               else 'la propia retira métricas' if not (f['wy_sp'] or f['sc_sp'])
               else 'difieren en las dos direcciones')
    vals = [f['pos'], f['cid'], f['txt'],
            lista(f['cw']), lista(f['pw']), lista(f['wy_com']), lista(f['wy_sc']),
            lista(f['wy_sp']),
            lista(f['sc']), lista(f['ps']), lista(f['sc_com']), lista(f['sc_sc']),
            lista(f['sc_sp']),
            round(f['solap'], 1), lectura, f['cob'], f['fte'], f['ctx']]
    for j, v in enumerate(vals, 1):
        c = o.cell(i, j, v)
        c.alignment = WRAP
    o.cell(i, 6).fill = F_AMBAS
    o.cell(i, 11).fill = F_AMBAS
    o.cell(i, 7).fill = F_CLUB
    o.cell(i, 12).fill = F_CLUB
    o.cell(i, 8).fill = F_PROP
    o.cell(i, 13).fill = F_PROP
    if f['sin_club']:
        o.cell(i, 15).fill = F_ALERTA
for j, w in enumerate((12, 9, 40, 26, 26, 24, 22, 24, 26, 30, 26, 22, 28, 12, 26, 12, 16, 14), 1):
    o.column_dimensions[get_column_letter(j)].width = w

# ---- detalle por fuente ----
for nombre, det in (('Wyscout · detalle', det_wy), ('SICS · detalle', det_sc)):
    o = out.create_sheet(nombre)
    H = ['Puesto', 'ID', 'Criterio', 'Columna real', 'Club', 'Propia', 'Estado']
    cabecera(o, H)
    for i, t in enumerate(sorted(det), 2):
        for j, v in enumerate(t, 1):
            o.cell(i, j, v).alignment = TOP
        o.cell(i, 7).fill = {'ambas': F_AMBAS, 'solo club': F_CLUB,
                             'solo propia': F_PROP}[t[6]]
    for col, w in zip('ABCDEFG', (12, 9, 40, 42, 8, 8, 14)):
        o.column_dimensions[col].width = w

# ---- métricas más usadas ----
o = out.create_sheet('Métricas más usadas')
H = ['Fuente', 'Columna real', 'Criterios · club', 'Criterios · propia', 'Diferencia', 'Uso']
cabecera(o, H)
r = 2
for etq, kc, kp in (('Wyscout', 'cw', 'pw'), ('SICS', 'sc', 'ps')):
    cc = collections.Counter(m for f in filas for m in f[kc])
    cp = collections.Counter(m for f in filas for m in f[kp])
    for m in sorted(set(cc) | set(cp), key=lambda x: (-(cc[x] + cp[x]), x)):
        uso = ('las dos' if cc[m] and cp[m]
               else 'solo el club' if cc[m] else 'solo la propia')
        for j, v in enumerate([etq, m, cc[m], cp[m], cp[m] - cc[m], uso], 1):
            o.cell(r, j, v).alignment = TOP
        o.cell(r, 6).fill = {'las dos': F_AMBAS, 'solo el club': F_CLUB,
                             'solo la propia': F_PROP}[uso]
        r += 1
for col, w in zip('ABCDEF', (12, 46, 15, 16, 12, 16)):
    o.column_dimensions[col].width = w

# ---- eventing ----
o = out.create_sheet('Eventing (JSON)')
o['A1'] = ('El mapeo del club cita el eventing en texto libre (mezcla nombres de evento reales '
           'con descripciones tipo "coordenadas" o "secuencias"). Solo se compara lo que resuelve '
           'a un evento o tag real del JSON; el resto se lista aparte.')
o['A1'].alignment = Alignment(wrap_text=True, vertical='top')
o.merge_cells('A1:H1')
H = ['Puesto', 'ID', 'Criterio', 'Club · eventos/tags reales', 'Propia · eventos/tags',
     'En ambas', 'Club · texto libre', 'Propia · derivaciones']
cabecera(o, H, fila=3)
for i, f in enumerate(filas, 4):
    vals = [f['pos'], f['cid'], f['txt'], lista(f['cj']), lista(f['pj']), lista(f['j_com']),
            lista(f['cj_desc']), lista([m.split(':', 1)[1] for m in f['pj_der']])]
    for j, v in enumerate(vals, 1):
        o.cell(i, j, v).alignment = WRAP
    o.cell(i, 6).fill = F_AMBAS
for col, w in zip('ABCDEFGH', (12, 9, 38, 30, 34, 28, 26, 30)):
    o.column_dimensions[col].width = w

# ---- métricas citadas que no existen ----
o = out.create_sheet('Citas sin columna real')
o['A1'] = ('Métricas que el mapeo del club cita y que no tienen columna en el export. '
           'No es un error del club: son huecos del proveedor o nombres que cambiaron.')
o['A1'].alignment = Alignment(wrap_text=True, vertical='top')
o.merge_cells('A1:E1')
H = ['ID', 'Puesto', 'Fuente', 'Métrica citada', 'Qué pasa']
cabecera(o, H, fila=3)
vistos = sorted(set(huerf))
for i, (cid, fte, m, motivo) in enumerate(vistos, 4):
    for j, v in enumerate([cid, POS_DE.get(cid, '—'), fte, m, motivo], 1):
        o.cell(i, j, v).alignment = TOP
    o.cell(i, 5).fill = F_ALERTA
for col, w in zip('ABCDE', (10, 13, 11, 46, 46))  :
    o.column_dimensions[col].width = w

# ---- criterios sin par ----
o = out.create_sheet('Criterios sin par')
H = ['ID', 'Estado', 'Detalle']
cabecera(o, H)
r = 2
for cid in sorted(f['cid'] for f in filas if f['sin_club']):
    for j, v in enumerate([cid, 'solo en la opción propia',
                           TXT_DE[cid] + ' — el Excel del club no lo tenía'], 1):
        o.cell(r, j, v).alignment = TOP
    r += 1
for cid, motivo in sorted(RETIRADOS.items()):
    for j, v in enumerate([cid, 'solo en el mapeo del club', motivo], 1):
        o.cell(r, j, v).alignment = TOP
    r += 1
for col, w in zip('ABC', (12, 26, 110)):
    o.column_dimensions[col].width = w

out.save(OUT)

# ---------------- consola ----------------
print(f'OK · {OUT}')
print(f'  Wyscout  club {tot_cw:4} refs / {len({m for f in filas for m in f["cw"]}):3} columnas'
      f'   ·   propia {tot_pw:4} refs / {len({m for f in filas for m in f["pw"]}):3} columnas')
print(f'  SICS     club {tot_cs:4} refs / {len({m for f in filas for m in f["sc"]}):3} columnas'
      f'   ·   propia {tot_ps:4} refs / {len({m for f in filas for m in f["ps"]}):3} columnas')
print(f'  solapamiento WY  ambas {sum(len(f["wy_com"]) for f in filas):4}'
      f'  solo club {sum(len(f["wy_sc"]) for f in filas):4}'
      f'  solo propia {sum(len(f["wy_sp"]) for f in filas):4}')
print(f'  solapamiento SICS ambas {sum(len(f["sc_com"]) for f in filas):4}'
      f'  solo club {sum(len(f["sc_sc"]) for f in filas):4}'
      f'  solo propia {sum(len(f["sc_sp"]) for f in filas):4}')
print(f'  "solo club" WY  reasignadas {reasig["wy"]:3} · sin usar {abandon["wy"]:3} {abandon_col["wy"]}')
print(f'  "solo club" SICS reasignadas {reasig["sc"]:3} · sin usar {abandon["sc"]:3}')
print(f'  criterios idénticos '
      f'{sum(1 for f in filas if not (f["wy_sc"] or f["wy_sp"] or f["sc_sc"] or f["sc_sp"]) and (f["cw"] or f["sc"]))}'
      f' · alta {sum(1 for f in filas if f["solap"] >= 60)}'
      f' · media {sum(1 for f in filas if 30 <= f["solap"] < 60)}'
      f' · baja {sum(1 for f in filas if f["solap"] < 30)}')
print(f'  citas del club "como contexto": {sum(f["ctx"] for f in filas)}')
print(f'  citas del club sin columna real: {len(vistos)}')
