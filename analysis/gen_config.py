"""
Genera config/ desde el material de análisis. Reproducible: se vuelve a correr
cada vez que cambie el catálogo, los pesos o el mapeo.

    python3 analysis/gen_config.py

Salidas:
  config/criterios.yaml              91 criterios, por puesto, con el peso por defecto
  config/perfiles.yaml               los 12 perfiles y su vector de pesos (§3.4)
  config/mapeo_wyscout.yaml          criterio -> columnas de Wyscout
  config/mapeo_sics.yaml             criterio -> columnas del CSV y del eventing
  config/diccionario_wyscout.yaml    nombre citado por el club -> columna real
  config/diccionario_sics.yaml       ídem para SICS
  config/export_wyscout.yaml         estructura del export: pares de encabezado
  config/pesos_contexto.yaml         factores por liga y equipo (plantilla vacía)
  config/filtros.yaml                filtros a demanda (§5.9)

Un archivo de mapeo por proveedor, como exige la decisión de §5.1: cada proveedor
tiene su propio modelo. Mover una métrica de un criterio a otro, o sacarla de
todos, es editar estos YAML — nunca tocar el pipeline (§5.17).

Verifica lo que emite: además de comprobar que cada perfil suma 1.00, relee el
Excel del club y falla si `catalogo.py` se ha desincronizado de él.
"""
import ast
import collections
import datetime
import sys

import openpyxl
import yaml

sys.path.insert(0, 'analysis')

from catalogo import (CATALOGO, PESOS, PERFILES, PERFILES_POR_PUESTO,  # noqa: E402
                      NOMBRES_PDF, RETIRADOS_CATALOGO)
from metricas_por_criterio import M, PARES_WY                          # noqa: E402

OUT = 'config/'
VERSION = '2026-09-27'
FUENTE_XLSX = 'data/260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx'
ORDEN = ['Arquero', 'Central', 'Lateral', 'Mediocentro',
         '2 altura', '3 altura', 'Extremo', 'Delantero']

# los diccionarios de traducción viven en gen_cobertura.py; se leen sin ejecutarlo
_src = ast.parse(open('analysis/gen_cobertura.py', encoding='utf-8').read())
_G = {n.targets[0].id: ast.literal_eval(n.value)
      for n in _src.body
      if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', None) in ('WY', 'SC')}
DIC_WY, DIC_SC = _G['WY'], _G['SC']


def volcar(nombre, cabecera, datos):
    txt = yaml.safe_dump(datos, allow_unicode=True, sort_keys=False, width=100)
    with open(OUT + nombre, 'w', encoding='utf-8') as f:
        f.write(cabecera.rstrip() + '\n\n' + txt)
    print(f'  {OUT + nombre}')


def cab(titulo, fuente, extra=''):
    return (f'# {titulo}\n'
            f'# Generado por analysis/gen_config.py el {VERSION}. No editar a mano\n'
            f'# salvo que se sepa lo que se hace: hay un generador que lo sobrescribe.\n'
            f'# Fuente: {fuente}\n'
            + (f'#\n# {extra}\n' if extra else ''))


# ---------------- criterios y pesos ----------------
criterios = {'version': VERSION,
             'fuente': f'{FUENTE_XLSX} (hoja 1.Criterios)',
             'total': len(CATALOGO),
             'puestos': {}}
for pos in ORDEN:
    items = [(cid, txt) for p, cid, txt in CATALOGO if p == pos]
    criterios['puestos'][pos] = {
        'n': len(items),
        'perfiles': PERFILES_POR_PUESTO[pos],
        'suma_pesos': round(sum(PESOS[c] for c, _ in items), 4),
        'criterios': [{'id': c, 'nombre': t, 'peso_defecto': PESOS[c]}
                      for c, t in items],
    }
criterios['ids_retirados'] = RETIRADOS_CATALOGO
criterios['renombrados_desde_pdf'] = NOMBRES_PDF
volcar('criterios.yaml',
       cab('CATÁLOGO DE CRITERIOS DEL CLUB · PESOS POR DEFECTO',
           f'{FUENTE_XLSX} via analysis/catalogo.py',
           'peso_defecto = media simple de los perfiles del puesto (§5.19), que es '
           'lo que usa el ranking por defecto. Para ordenar por un perfil concreto, '
           'ver config/perfiles.yaml. Los pesos los fija el club y cambian con el '
           'tiempo (§5.7). Cada puesto suma 1.00; el generador lo verifica.'),
       criterios)

# ---------------- perfiles ----------------
perfiles = {'version': VERSION,
            'fuente': f'{FUENTE_XLSX} (hoja 1.Criterios)',
            'total': len(PERFILES),
            'regla_ranking_defecto': 'media simple de los perfiles del puesto',
            'perfiles': {}}
for pos in ORDEN:
    for pid in PERFILES_POR_PUESTO[pos]:
        e = PERFILES[pid]
        perfiles['perfiles'][pid] = {
            'puesto': pos,
            'nombre': e['nombre'],
            'rotulo_archivo': e['rotulo_archivo'],
            'suma_pesos': round(sum(e['pesos'].values()), 4),
            'pesos': dict(e['pesos']),
        }
volcar('perfiles.yaml',
       cab('PERFILES POR PUESTO · UN VECTOR DE PESOS POR PERFIL',
           f'{FUENTE_XLSX} via analysis/catalogo.py',
           'Un perfil NO cambia el catálogo de criterios del puesto: usa los mismos '
           'criterio_id y solo cambia cuánto pesa cada uno (§3.4). Cada perfil suma '
           '1.00. El ranking por defecto es la media simple de los perfiles del '
           'puesto; "Ordenar por perfil X" usa el vector de X (§5.19). Añadir o '
           'repesar un perfil es editar esto, nunca el pipeline (§5.7).'),
       perfiles)

# ---------------- mapeo por proveedor ----------------
def bloque(cid, campos):
    e = M[cid]
    d = {'criterio': next(t for _, i, t in CATALOGO if i == cid)}
    d.update({k: (e[k] or None) for k in campos})
    d['kpi'] = e['kpi']
    d['fidelidad'] = e['fid_wy'] if campos == ['wy'] else e['fid_sics']
    if e['nota']:
        d['nota'] = e['nota']
    return d


for prov, campos, arch in [('wyscout', ['wy'], 'mapeo_wyscout.yaml'),
                           ('sics', ['csv', 'json'], 'mapeo_sics.yaml')]:
    datos = {'version': VERSION, 'proveedor': prov,
             'fidelidad_resumen': dict(collections.Counter(
                 M[c]['fid_wy'] if prov == 'wyscout' else M[c]['fid_sics']
                 for _, c, _ in CATALOGO)),
             'criterios': {c: bloque(c, campos) for _, c, _ in CATALOGO}}
    volcar(arch,
           cab(f'MAPEO CRITERIO → MÉTRICAS · {prov.upper()}',
               'analysis/metricas_por_criterio.py',
               'Revisable con el gerente deportivo (§5.17): una métrica puede cambiar de '
               'criterio o salir de todos. Editar aquí, no en el código. '
               "fidelidad: mide | aproxima | no mide. 'no mide' = el dato de eventos no "
               'puede medirlo por construcción (§5.16), no es un hueco por llenar.'),
           datos)

# ---------------- diccionarios de traducción ----------------
for prov, dic, arch in [('wyscout', DIC_WY, 'diccionario_wyscout.yaml'),
                        ('sics', DIC_SC, 'diccionario_sics.yaml')]:
    sin_col = sorted(k for k, v in dic.items() if v is None)
    volcar(arch,
           cab(f'DICCIONARIO DE TRADUCCIÓN · {prov.upper()}',
               'analysis/gen_cobertura.py',
               'Nombre tal como lo cita el club -> nombre real de la columna del export. '
               f'null = la métrica citada no existe en el export ({len(sin_col)} casos).'),
           {'version': VERSION, 'proveedor': prov,
            'entradas': len(dic), 'sin_columna_real': sin_col,
            'traduccion': dict(sorted(dic.items()))})

# ---------------- estructura del export de Wyscout ----------------
# El export trae encabezados combinados de dos celdas ("Pases / logrados"): la
# segunda columna llega sin nombre. El parser de src/ los desdobla con esto, y
# así produce exactamente los nombres que usa mapeo_wyscout.yaml (§4.4).
volcar('export_wyscout.yaml',
       cab('ESTRUCTURA DEL EXPORT DE WYSCOUT · PARES DE ENCABEZADO',
           'analysis/metricas_por_criterio.py (PARES_WY)',
           'Encabezado combinado del export -> nombre de cada una de sus dos columnas. '
           'Ojo: no todos son total/éxito; "Balones perdidos / propia mitad" es total '
           'y subconjunto por zona (§4.4).'),
       {'version': VERSION, 'proveedor': 'wyscout',
        'pares': {k: list(v) for k, v in PARES_WY.items()}})

# ---------------- plantillas a rellenar ----------------
volcar('pesos_contexto.yaml',
       cab('FACTORES DE AJUSTE POR LIGA Y POR EQUIPO', 'pendiente: los define el club (§5.7)',
           'PLANTILLA VACÍA. Un 85 en Serie B ecuatoriana y un 85 en Primera de Uruguay '
           'no son el mismo jugador (§5.4). El factor se aplica DESPUÉS del score y se '
           'declara en el informe.'),
       {'version': VERSION,
        'ligas': {n: {'factor': None, 'nota': 'pendiente de definir con el club'}
                  for n in ['Ecuador Serie A', 'Ecuador Serie B', 'Uruguay Primera',
                            'Colombia Primera', 'Panama LPF', 'Venezuela Primera']},
        'equipos': {}})

volcar('filtros.yaml',
       cab('FILTROS A DEMANDA', 'CLAUDE.md §5.9',
           'Ningún filtro es parte del modelo: se aplican sobre el ranking ya calculado.'),
       {'version': VERSION,
        'principales': {'edad': {'activo': False, 'min': None, 'max': None},
                        'costo': {'activo': False, 'max_eur': None},
                        'pie_dominante': {'activo': False, 'valor': None}},
        'disponibles_apagados': {'altura': {'activo': False, 'min_cm': None},
                                 'cupo_extranjeros': {'activo': False},
                                 'altitud': {'activo': False},
                                 'lateralidad': {'activo': False}},
        'umbral_minutos': {'activo': True, 'minimo': 600,
                           'nota': 'referencia, pendiente de fijar (§8 Convenciones)'}})

# ---------------- verificación ----------------
err = []
for pos, d in criterios['puestos'].items():
    if abs(d['suma_pesos'] - 1.0) > 1e-6:
        err.append(f'{pos}: los pesos por defecto suman {d["suma_pesos"]}, no 1.00')
for pid, d in perfiles['perfiles'].items():
    if abs(d['suma_pesos'] - 1.0) > 1e-6:
        err.append(f'perfil {pid}: los pesos suman {d["suma_pesos"]}, no 1.00')
    cat = {c for p, c, _ in CATALOGO if p == d['puesto']}
    if set(d['pesos']) != cat:
        err.append(f'perfil {pid}: sus criterios no son los del puesto {d["puesto"]}')

# relee el Excel del club: catalogo.py no puede desincronizarse de la fuente
_COL = {1: 'Central', 4: 'Mediocentro', 7: 'Delantero', 10: 'Arquero',
        13: 'Lateral', 16: '2 altura', 19: '3 altura', 22: 'Extremo'}
_xl = openpyxl.load_workbook(FUENTE_XLSX, data_only=True)['1.Criterios']
_rows = [list(r) for r in _xl.iter_rows(values_only=True)]
_por_nombre = {(p, t.strip()): c for p, c, t in CATALOGO}


def _txt(v):
    """Texto de una celda, o '' si está vacía o solo trae espacios.

    El club borró el rótulo TOTAL del Mediocentro en la entrega del 2026-09-20 y
    dejó tres espacios en su lugar. Una celda en blanco no puede tumbar la
    verificación: la fila de cierre se localiza por el bloque, no por el rótulo.
    """
    return v.strip() if isinstance(v, str) else ('' if v is None else str(v))


# filas de cierre de cada bloque: la que lleva TOTAL en alguna columna. Se buscan
# una vez y sobre toda la fila, para que borrar un rótulo suelto no rompa nada.
_cierres = [i for i, r in enumerate(_rows)
            if any(_txt(v) == 'TOTAL' for v in r)]
_visto = set()
for _hdr in (1, 23):                       # los dos bloques de perfiles del Excel
    _fin = next((i for i in _cierres if i > _hdr), len(_rows))
    for _col, _pos in _COL.items():
        _rot = _rows[_hdr][_col]
        _pesos = {}
        for _r in _rows[_hdr + 1:_fin]:
            _nom = _txt(_r[_col])
            if not _nom:
                continue
            _cid = _por_nombre.get((_pos, _nom))
            if _cid is None:
                err.append(f'{_pos}: el Excel cita un criterio que no está en el '
                           f'catálogo: {_r[_col]!r}')
                continue
            _pesos[_cid] = _r[_col + 1]
        if not _pesos:
            continue
        _pid = next((k for k, v in PERFILES.items()
                     if v['rotulo_archivo'] == _rot), None)
        if _pid is None:
            err.append(f'el Excel trae un perfil que catalogo.py no tiene: {_rot!r}')
            continue
        _visto.add(_pid)
        if PERFILES[_pid]['pesos'] != _pesos:
            err.append(f'perfil {_pid}: los pesos de catalogo.py no coinciden con '
                       f'los del Excel')
if _visto != set(PERFILES):
    err.append(f'perfiles en catalogo.py que el Excel no trae: '
               f'{sorted(set(PERFILES) - _visto)}')
# los pares deben ser exactamente los encabezados combinados del export real
_wy = openpyxl.load_workbook('data/Player stats A. Londoño - Wyscout.xlsx',
                             data_only=True).worksheets[0]
_h = [c.value for c in _wy[1]]
_comb = {_h[i].strip() for i in range(len(_h) - 1) if _h[i] and _h[i + 1] is None}
if _comb != set(PARES_WY):
    err.append(f'PARES_WY no coincide con los encabezados combinados del export: '
               f'sobran {sorted(set(PARES_WY) - _comb)}, faltan {sorted(_comb - set(PARES_WY))}')
if len(CATALOGO) != len({c for _, c, _ in CATALOGO}):
    err.append('hay criterio_id repetidos')
faltan = [c for _, c, _ in CATALOGO if c not in M]
if faltan:
    err.append(f'criterios sin mapeo: {faltan}')
if err:
    print('VERIFICACIÓN FALLIDA:')
    for e in err:
        print('  ·', e)
    sys.exit(1)
print(f'\nOK · {len(CATALOGO)} criterios · 8 puestos · {len(PERFILES)} perfiles, '
      f'todos suman 1.00 y coinciden con el Excel del club · '
      f'2 mapeos por proveedor · 2 diccionarios · {len(PARES_WY)} pares del export Wyscout')
