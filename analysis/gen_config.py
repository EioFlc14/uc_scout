"""
Genera config/ desde el material de análisis. Reproducible: se vuelve a correr
cada vez que cambie el catálogo, los pesos o el mapeo.

    python3 analysis/gen_config.py

Salidas:
  config/criterios.yaml              91 criterios, por puesto, con peso (§3.2)
  config/mapeo_wyscout.yaml          criterio -> columnas de Wyscout
  config/mapeo_sics.yaml             criterio -> columnas del CSV y del eventing
  config/diccionario_wyscout.yaml    nombre citado por el club -> columna real
  config/diccionario_sics.yaml       ídem para SICS
  config/pesos_contexto.yaml         factores por liga y equipo (plantilla vacía)
  config/filtros.yaml                filtros a demanda (§5.9)

Un archivo de mapeo por proveedor, como exige la decisión de §5.1: cada proveedor
tiene su propio modelo. Mover una métrica de un criterio a otro, o sacarla de
todos, es editar estos YAML — nunca tocar el pipeline (§5.17).
"""
import ast
import collections
import datetime
import sys

import yaml

sys.path.insert(0, 'analysis')

from catalogo import CATALOGO, PESOS, NOMBRES_PDF, RETIRADOS_CATALOGO  # noqa: E402
from metricas_por_criterio import M                                    # noqa: E402

OUT = 'config/'
VERSION = '2026-08-30'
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
             'fuente': 'data/criterios_finales.xlsx (hoja 1.Criterios)',
             'total': len(CATALOGO),
             'puestos': {}}
for pos in ORDEN:
    items = [(cid, txt) for p, cid, txt in CATALOGO if p == pos]
    criterios['puestos'][pos] = {
        'n': len(items),
        'suma_pesos': round(sum(PESOS[c] for c, _ in items), 4),
        'criterios': [{'id': c, 'nombre': t, 'peso': PESOS[c]} for c, t in items],
    }
criterios['ids_retirados'] = RETIRADOS_CATALOGO
criterios['renombrados_desde_pdf'] = NOMBRES_PDF
volcar('criterios.yaml',
       cab('CATÁLOGO DE CRITERIOS Y PESOS DEL CLUB',
           'data/criterios_finales.xlsx via analysis/catalogo.py',
           'Los pesos los fija el club y cambian con el tiempo (§5.7). '
           'Cada puesto suma 1.00; el generador lo verifica.'),
       criterios)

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
        err.append(f'{pos}: los pesos suman {d["suma_pesos"]}, no 1.00')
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
print(f'\nOK · {len(CATALOGO)} criterios · 8 puestos, todos suman 1.00 · '
      f'2 mapeos por proveedor · 2 diccionarios')
