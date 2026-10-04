"""Documento para el gerente deportivo: cómo se mide cada criterio y qué decidir.

Entrada:  analysis/doc_metricas_cuerpo.md  (texto, editado a mano, con {{marcadores}})
          config/                          (indicadores, derivadas, recetas, mapeos, perfiles)
Salida:   analysis/Metricas_nuevas_y_decisiones.md

Los marcadores se rellenan desde config/, para que el documento no se quede
atrás cuando cambie un umbral, un peso o el número de criterios cubiertos:

  {{fecha}} {{version_config}} {{total_criterios}}
  {{criterios_sics}} {{criterios_wyscout}}        criterios con indicadores
  {{n_derivadas}}                                 métricas derivadas del JSON
  {{recetas_verificadas}} {{recetas_coherentes}}  estado de las recetas
  {{<parámetro>}}                                 de config/derivadas_sics.yaml
  {{peso:<criterio_id>}}                          peso máximo en algún perfil

Un marcador desconocido hace fallar el generador: nunca sale un {{…}} al documento.
El anexo, criterio por criterio, se genera entero desde config/.

Uso:  uv run python analysis/gen_doc_metricas.py
"""
import datetime
import re
import sys
from pathlib import Path

import yaml

from uc_scout.rutas import CONFIG
from uc_scout.scoring.motor import version_config

AQUI = Path(__file__).parent
CUERPO = AQUI / 'doc_metricas_cuerpo.md'
SALIDA = AQUI / 'Metricas_nuevas_y_decisiones.md'

# Los 21 criterios del bloque 1 (§4.7): el documento cubre los que vinieron después.
BLOQUE_1 = set('GK_005 CB_004 CB_008 CB_009 FB_005 FB_006 FB_012 FB_013 DM_003 DM_004 DM_005 '
               'DM_007 TH_004 TH_007 TH_008 WG_013 WG_006 WG_011 ST_002 ST_006 ST_008'.split())
SENTIDO = {'mas': 'más es mejor', 'menos': 'menos es mejor', 'sin_definir': 'se muestra, no puntúa'}
PROVEEDORES = {'sics': 'SICS', 'wyscout': 'Wyscout'}


def carga(nombre: str) -> dict:
    with open(CONFIG / nombre, encoding='utf-8') as f:
        return yaml.safe_load(f)


def contexto() -> dict:
    cri = carga('criterios.yaml')['puestos']
    per = carga('perfiles.yaml')['perfiles']
    ind = {p: carga(f'indicadores_{p}.yaml')['criterios'] for p in PROVEEDORES}
    der = carga('derivadas_sics.yaml')
    rec = carga('recetas_sics_json.yaml')['resumen']
    peso = {}
    for p in per.values():
        for c, w in p['pesos'].items():
            peso[c] = max(peso.get(c, 0), w)
    valores = {
        'fecha': str(datetime.date.today()), 'version_config': version_config(),
        'total_criterios': sum(len(b['criterios']) for b in cri.values()),
        'criterios_sics': len(ind['sics']), 'criterios_wyscout': len(ind['wyscout']),
        'n_derivadas': len(der['metricas']),
        'recetas_verificadas': rec.get('verificada', 0), 'recetas_coherentes': rec.get('coherente', 0),
    }
    for k, v in der['parametros'].items():
        if not isinstance(v, list):
            valores[k] = f'{v:g}' if isinstance(v, float) else v
    valores.update({f'peso:{c}': f'{round(w * 100)} %' for c, w in peso.items()})
    return {'valores': valores, 'cri': cri, 'ind': ind, 'peso': peso, 'deriv': set(der['metricas'])}


def rellenar(texto: str, valores: dict) -> str:
    texto = re.sub(r'\A<!--.*?-->\s*', '', texto, flags=re.S)       # comentario de cabecera
    faltan = sorted(set(re.findall(r'{{([^}]+)}}', texto)) - set(valores))
    if faltan:
        sys.exit(f'Marcadores desconocidos en {CUERPO.name}: {faltan}')
    return re.sub(r'{{([^}]+)}}', lambda m: str(valores[m.group(1)]), texto)


def anexo(ctx: dict) -> str:
    mapeo = {p: carga(f'mapeo_{p}.yaml')['criterios'] for p in PROVEEDORES}
    T2 = {c for c, v in ctx['ind']['sics'].items()
          if any(i[k] in ctx['deriv'] for i in v['indicadores'] for k in ('num', 'den') if k in i)}

    def formula(i):
        def col(c):
            return f'`{c}`' + (' ★' if c in ctx['deriv'] else '')
        t = i['tipo']
        if t == 'por90':
            return f"{col(i['num'])} por 90'"
        if t == 'proporcion':
            return f"{col(i['num'])} / {col(i['den'])} (%)"
        if t == 'cociente':
            return f"{col(i['num'])} / {col(i['den'])}"
        return f"({col(i['num'])} − {col(i['resta'])}) por 90'"

    out = []
    for puesto, b in ctx['cri'].items():
        filas = [c for c in b['criterios'] if c['id'] not in BLOQUE_1
                 and any(c['id'] in ctx['ind'][p] for p in PROVEEDORES)]
        if not filas:
            continue
        out.append(f'\n### {puesto}\n')
        for c in filas:
            cid = c['id']
            tanda = 'métricas nuevas en SICS' if cid in T2 else 'columnas del proveedor'
            out.append(f"\n#### `{cid}` · {c['nombre']}\n\n"
                       f"Peso máximo en algún perfil: **{round(ctx['peso'][cid] * 100)} %** · {tanda}\n")
            for p, nom in PROVEEDORES.items():
                if cid not in ctx['ind'][p]:
                    out.append(f"\n**{nom}:** no lo mide (`{mapeo[p][cid]['fidelidad']}`).\n")
                    continue
                out.append(f"\n**{nom}** (fidelidad: {mapeo[p][cid]['fidelidad']})\n\n"
                           '| Indicador | Cálculo | Sentido |\n|---|---|---|')
                for i in ctx['ind'][p][cid]['indicadores']:
                    out.append(f"| {i['id']} | {formula(i)} | {SENTIDO[i.get('sentido', 'mas')]} |")
                nu = ctx['ind'][p][cid].get('no_usadas') or {}
                if nu:
                    out.append('\nMétricas del mapeo que no entran:\n')
                    out.extend(f'- `{k}`: {v}' for k, v in nu.items())
    return '\n'.join(out) + '\n'


def main():
    ctx = contexto()
    texto = rellenar(CUERPO.read_text(encoding='utf-8'), ctx['valores']).rstrip() + '\n' + anexo(ctx)
    SALIDA.write_text(texto, encoding='utf-8')
    n = texto.count('\n#### `')
    print(f'{SALIDA.relative_to(AQUI.parent)} · {n} criterios en el anexo · config {ctx["valores"]["version_config"]}')


if __name__ == '__main__':
    main()
