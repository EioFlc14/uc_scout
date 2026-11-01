"""
Cómo se mide hoy cada criterio, por proveedor: criterio → indicadores → columnas,
y qué parte de eso tiene dato con lo que ha llegado. Para revisarlo con el club
(§5.17): "con los datos que tenemos, esto es lo que se puede medir y así lo medimos".

    uv run python analysis/gen_medicion_actual.py
    → analysis/Medicion_actual_por_proveedor.xlsx

Sale de config/ (criterios, perfiles, mapeo_<proveedor>, indicadores_<proveedor>,
derivadas_sics) y de data/processed/ (hay que correr antes el pipeline): un
indicador "tiene dato" en una liga si al menos un jugador de esa liga lo tiene.
Wyscout se cuenta sobre las ligas de su export de liga entera; SICS, sobre sus CSV
de temporada.

Hojas:
  Léeme       los tres niveles, los estados y de dónde salen hoy los datos
  Resumen     un criterio por fila: peso del club y estado hoy en cada proveedor
  Detalle     un indicador por fila: cómo se calcula, con qué columnas y en
              cuántas ligas tiene dato hoy
  Pesos       el peso de cada criterio en cada perfil del club
"""
import sys
from pathlib import Path

import openpyxl
import pandas as pd
import yaml
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'src'))

from uc_scout.rutas import CONFIG, DATA  # noqa: E402
from uc_scout.scoring.motor import version_config  # noqa: E402

OUT = RAIZ / 'analysis' / 'Medicion_actual_por_proveedor.xlsx'
PROVEEDORES = {'sics': 'SICS', 'wyscout': 'Wyscout'}
SENTIDO = {'mas': 'más es mejor', 'menos': 'menos es mejor', 'sin_definir': 'estilo: se muestra, no puntúa'}

CAB = Font(bold=True, color='FFFFFF')
FONDO = PatternFill('solid', fgColor='1F3864')
GRIS = Font(color='808080', italic=True)


def _yaml(nombre: str) -> dict:
    with open(CONFIG / nombre, encoding='utf-8') as f:
        return yaml.safe_load(f)


def como_se_calcula(ind: dict) -> str:
    t, num, den, resta = ind['tipo'], ind.get('num'), ind.get('den'), ind.get('resta')
    if t == 'por90':
        return f'{num} por 90 minutos'
    if t == 'proporcion':
        return f'% = {num} / {den}'
    if t == 'diferencia_por90':
        return f'({num} − {resta}) por 90 minutos'
    if t == 'cociente':
        return f'{num} / {den}'
    return t


def columnas(ind: dict) -> list[str]:
    return [ind[k] for k in ('num', 'den', 'resta') if ind.get(k)]


def disponibilidad(proveedor: str) -> tuple[dict, dict, int]:
    """Cuántas ligas × temporada tienen dato hoy en cada (criterio, indicador), sobre
    cuántas ligas existe el puesto del criterio, y el total de ligas del proveedor.
    El puesto cuenta: SICS no tiene 2 altura, y sus criterios no están "sin dato"
    sino sin jugadores a los que aplicarlos."""
    i = pd.read_parquet(DATA / 'processed' / f'{proveedor}_indicadores.parquet',
                        columns=['jugador', 'liga', 'temporada', 'criterio_id', 'indicador', 'valor'])
    if proveedor == 'wyscout':                       # solo las ligas del export de liga entera
        i = i[i.jugador.str.startswith('liga:')]
    i = i.assign(con=i.valor.notna())
    g = i.groupby(['criterio_id', 'indicador', 'liga', 'temporada']).con.any()
    con = g.groupby(level=['criterio_id', 'indicador']).sum().to_dict()
    ligas_puesto = i.groupby('criterio_id')[['liga', 'temporada']].apply(
        lambda x: len(x.drop_duplicates())).to_dict()
    return con, ligas_puesto, int(i[['liga', 'temporada']].drop_duplicates().shape[0])


def estado(proveedor: str, fidelidad: str, inds: list[dict], disp: dict, total: int, quitar: bool) -> str:
    if fidelidad == 'no mide':
        return 'No se mide: el dato de eventos no puede medirlo'
    if total == 0:
        return 'El puesto no existe en este proveedor'
    puntuan = [x for x in inds if x.get('sentido', 'mas') != 'sin_definir']
    if not puntuan:
        return 'Sin indicadores'
    n = [disp.get(x['id'], 0) for x in puntuan]
    completos = sum(v == total for v in n)
    if quitar:            # Wyscout: un indicador sin dato en la liga sale y el criterio sigue
        if completos == len(puntuan):
            return 'Se mide completo'
        if completos == 0 and max(n) == 0:
            return 'Sin dato hoy'
        return f'Se mide con {completos} de {len(puntuan)} indicadores'
    if min(n) == total:   # SICS: si falta un indicador en la liga, el criterio queda sin dato ahí
        return 'Se mide completo'
    if min(n) == 0:
        return 'Sin dato hoy'
    return f'Se mide en {min(n)} de {total} ligas'


def construir() -> dict[str, pd.DataFrame]:
    cat = _yaml('criterios.yaml')['puestos']
    perfiles = _yaml('perfiles.yaml')['perfiles']
    derivadas = set(_yaml('derivadas_sics.yaml')['metricas'])
    faltan_wy = set(_yaml('export_wyscout_liga.yaml')['no_disponibles'])

    resumen, detalle = [], []
    por_prov = {}
    for p, nombre in PROVEEDORES.items():
        mapeo = _yaml(f'mapeo_{p}.yaml')['criterios']
        cfg = _yaml(f'indicadores_{p}.yaml')
        d, ligas_puesto, _ = disponibilidad(p)
        por_prov[p] = (mapeo, cfg, d, ligas_puesto, cfg.get('hueco_de_grupo') == 'quitar_indicador')

    for puesto, b in cat.items():
        for c in b['criterios']:
            cid = c['id']
            pesos = {perfiles[k]['nombre']: perfiles[k]['pesos'][cid] for k in b['perfiles']}
            fila = {'Puesto': puesto, 'ID': cid, 'Criterio': c['nombre'],
                    'Peso del club': ' · '.join(f'{k} {v:.0%}' for k, v in pesos.items()),
                    'Peso máximo': max(pesos.values())}
            for p, nombre in PROVEEDORES.items():
                mapeo, cfg, d, ligas_puesto, quitar = por_prov[p]
                total = ligas_puesto.get(cid, 0)
                m = mapeo.get(cid, {})
                fid = m.get('fidelidad', 'no mide')
                inds = (cfg['criterios'].get(cid) or {}).get('indicadores') or []
                disp = {x['id']: d.get((cid, x['id']), 0) for x in inds}
                est = estado(p, fid, inds, disp, total, quitar)
                fila[f'{nombre} · fidelidad'] = fid
                fila[f'{nombre} · hoy'] = est
                puntuan = [x for x in inds if x.get('sentido', 'mas') != 'sin_definir']
                fila[f'{nombre} · indicadores con dato en todas sus ligas'] = (
                    f'{sum(disp[x["id"]] == total for x in puntuan)} de {len(puntuan)}' if puntuan else '')
                for x in inds:
                    cols = columnas(x)
                    if p == 'sics' and set(cols) & derivadas:
                        origen = '★ calculada por nosotros desde el JSON de partido'
                    elif p == 'wyscout' and set(cols) & faltan_wy:
                        origen = 'columna que el export de liga no trae'
                    else:
                        origen = 'columna del export'
                    n = disp[x['id']]
                    detalle.append({
                        'Puesto': puesto, 'ID': cid, 'Criterio': c['nombre'], 'Proveedor': nombre,
                        'Fidelidad': fid, 'Estado del criterio hoy': est,
                        'Indicador': x['id'], 'Cómo se calcula': como_se_calcula(x),
                        'Sentido': SENTIDO[x.get('sentido', 'mas')],
                        'Columnas del proveedor': ' · '.join(cols), 'Origen': origen,
                        'Ligas con dato hoy': f'{n} de {total}',
                        'Tiene dato hoy': 'sí' if n == total else ('en parte' if n else 'no')})
                if not inds:
                    detalle.append({
                        'Puesto': puesto, 'ID': cid, 'Criterio': c['nombre'], 'Proveedor': nombre,
                        'Fidelidad': fid, 'Estado del criterio hoy': est,
                        'Indicador': '—', 'Cómo se calcula': m.get('nota') or m.get('kpi', ''),
                        'Sentido': '', 'Columnas del proveedor': '', 'Origen': '',
                        'Ligas con dato hoy': '', 'Tiene dato hoy': ''})
            resumen.append(fila)

    pesos = pd.DataFrame([{'Puesto': puesto, 'ID': c['id'], 'Criterio': c['nombre'],
                           **{perfiles[k]['nombre']: round(perfiles[k]['pesos'][c['id']] * 100)
                              for k in b['perfiles']}}
                          for puesto, b in cat.items() for c in b['criterios']])
    r = pd.DataFrame(resumen)
    r['Peso máximo'] = (r['Peso máximo'] * 100).round().astype(int).astype(str) + ' %'
    return {'Resumen': r, 'Detalle': pd.DataFrame(detalle), 'Pesos (%)': pesos}


def leeme(totales: dict) -> list[tuple[str, str]]:
    return [
        ('Qué es', 'Cómo se mide hoy cada uno de los 91 criterios del club con cada proveedor, y qué parte de '
                   'eso tiene dato con los archivos que han llegado. Sirve para revisar con el club qué se '
                   'puede medir ahora y cómo, y para decidir cambios (mover una métrica de criterio, sacarla, '
                   'añadir otra).'),
        ('Tres niveles', 'CRITERIO: lo que el club quiere evaluar, con su peso en cada perfil (los 91 del club). '
                         'INDICADOR: cada número con el que lo medimos (p. ej. "duelos defensivos por 90", '
                         '"% de duelos ganados"). COLUMNA: el dato crudo del proveedor. Cada indicador se pasa a '
                         'percentil 0-100 dentro de su liga y puesto, y el criterio es la media simple de sus '
                         'indicadores.'),
        ('Fidelidad', 'Nuestra valoración de cuánto mide el dato el criterio: "mide", "aproxima" o "no mide". '
                      '"No mide" = el dato de eventos no puede medirlo por construcción (coordinación de línea, '
                      'retornos, velocidad…): es del ojeador.'),
        ('Estado hoy', '"Se mide completo": todos sus indicadores tienen dato. "Se mide con X de Y indicadores" '
                       '(Wyscout): faltan columnas en el export de liga y el criterio se calcula con los que '
                       'quedan. "Se mide en X de Y ligas" (SICS): alguna liga no trae una columna. "Sin dato '
                       'hoy": hoy no tiene dato; su peso se reparte entre los demás criterios del perfil. '
                       '"El puesto no existe en este proveedor": SICS no distingue el 2 altura del pivote, y '
                       'todos van a Mediocentro. Las ligas se cuentan sobre las que tienen ese puesto.'),
        ('Datos de hoy · SICS', f'CSV de temporada de {totales["sics"]} ligas × temporada (14 países). Faltan los '
                                'JSON de partido: los indicadores marcados ★ (métricas de zona y secuencia que '
                                'calculamos desde el JSON) no tienen dato, y por eso 15 criterios salen "Sin dato '
                                'hoy" en SICS.'),
        ('Datos de hoy · Wyscout', f'Export de liga entera de {totales["wyscout"]} ligas (las siete del alcance), '
                                   'de los últimos 12 meses. No trae 16 columnas (despejes, balones perdidos y '
                                   'recuperados, entradas logradas, acciones…): los indicadores que las usan no '
                                   'tienen dato y el criterio se calcula con los demás.'),
        ('Qué se pide al club', 'Revisar, criterio por criterio, si los indicadores representan lo que el club '
                                'entiende por ese criterio, y señalar los que habría que cambiar. Los marcados '
                                '"estilo" no puntúan hasta que el club diga si más es mejor o peor.'),
    ]


def escribir(hojas: dict[str, pd.DataFrame], totales: dict) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Léeme'
    ws.append(['Cómo se mide hoy cada criterio, por proveedor'])
    ws['A1'].font = Font(bold=True, size=14)
    ws.append([f'Generado por analysis/gen_medicion_actual.py · versión de config {version_config()}'])
    ws['A2'].font = GRIS
    ws.append([])
    for k, v in leeme(totales):
        ws.append([k, v])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        ws.cell(ws.max_row, 2).alignment = Alignment(wrap_text=True, vertical='top')
    ws.column_dimensions['A'].width = 24
    ws.column_dimensions['B'].width = 110
    for nombre, df in hojas.items():
        ws = wb.create_sheet(nombre)
        ws.append(list(df.columns))
        for c in ws[1]:
            c.font, c.fill = CAB, FONDO
            c.alignment = Alignment(wrap_text=True, vertical='top')
        for fila in df.itertuples(index=False):
            ws.append([None if pd.isna(v) else v for v in fila])
        for i, col in enumerate(df.columns, 1):
            largo = max([len(str(col)) // 2] + [len(str(v)) for v in df[col].head(300)])
            ws.column_dimensions[get_column_letter(i)].width = min(max(9, largo + 2), 60)
        ws.freeze_panes = 'D2'
        ws.auto_filter.ref = ws.dimensions
    wb.save(OUT)


def main():
    hojas = construir()
    totales = {p: disponibilidad(p)[2] for p in PROVEEDORES}
    escribir(hojas, totales)
    r = hojas['Resumen']
    print(f'{OUT.relative_to(RAIZ)}: {len(r)} criterios · {len(hojas["Detalle"])} filas de detalle')
    for nombre in PROVEEDORES.values():
        print(f'  {nombre}:', r[f'{nombre} · hoy'].str.replace(r'\d+ de \d+', 'X de Y', regex=True)
              .value_counts().to_dict())


if __name__ == '__main__':
    main()
