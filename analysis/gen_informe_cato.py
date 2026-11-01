"""
El plantel de la Cato contra la Serie A 2026, para la sesión con el cuerpo técnico.

    uv run python analysis/gen_informe_cato.py
    → analysis/Informe_plantel_Cato.xlsx

Es la prueba de §7.3: si los números no coinciden con lo que el cuerpo técnico ya
sabe de sus propios jugadores, el mapeo está mal y hay que corregirlo antes de
mirar el mercado. Lee data/processed/ (hay que correr antes el pipeline) y usa
las mismas funciones que el dashboard, así que posición y puntos son exactamente
los del ranking.

Hojas:
  Léeme       cómo se lee, y lo que estos números todavía no tienen
  Resumen     un jugador por fila: SICS y Wyscout lado a lado, nunca promediados
  Perfiles    puntos y posición por cada perfil del puesto
  Criterios   jugador × criterio: score de cada proveedor y peso del club
  Para la sesión  los 3 criterios más altos y más bajos de cada jugador, para
              preguntar "¿coincide con lo que ven?"

Un jugador entra si jugó Serie A 2026 con la Cato según SICS, o si en el export
de liga de Wyscout de la Serie A su club actual es la Cato (o su filial U20). Los dos
proveedores se enlazan por la tabla maestra (processed/maestra.parquet).
"""
import sys
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'src'))

from uc_scout.app import datos  # noqa: E402
from uc_scout.ingest import obtener  # noqa: E402
from uc_scout.ingest.sics_csv import parsear_temporada  # noqa: E402
from uc_scout.rutas import DATA  # noqa: E402
from uc_scout.scoring.motor import perfil_defecto  # noqa: E402

OUT = RAIZ / 'analysis' / 'Informe_plantel_Cato.xlsx'
LIGA = {'sics': ('LIGAPRO SERIE A', '2026'), 'wyscout': ('Ecuador. Liga Pro', '2026')}
CSV_SICS = DATA / 'raw' / 'sics' / 'sics_temporada_LIGAPRO-SERIE-A_2026_completa.csv'
EQUIPO_SICS = 'UNIVERSIDAD CATOLICA'
EQUIPO_WY = 'liga:Universidad Católica'    # export de liga: club actual (§7.2 punto 24)
ORDEN = ['Arquero', 'Central', 'Lateral', 'Mediocentro', '2 altura', '3 altura', 'Extremo', 'Delantero']
TOP = 3

CAB = Font(bold=True, color='FFFFFF')
FONDO = PatternFill('solid', fgColor='1F3864')
GRIS = Font(color='808080', italic=True)


def plantel(d: datos.Datos, es_cato) -> pd.DataFrame:
    """Jugadores de la Cato con puesto en la liga y temporada de referencia, con su
    posición en el ranking por defecto de su puesto (contra toda la liga)."""
    liga, temp = LIGA[d.proveedor]
    p = d.perfiles[(d.perfiles.liga == liga) & (d.perfiles.temporada == temp)]
    filas = []
    for puesto in p.puesto.unique():
        r = datos.ranking(d, liga, temp, puesto, perfil_defecto(puesto))
        r['n_grupo'] = len(r)
        filas.append(r[r.jugador.map(es_cato)])
    out = pd.concat(filas, ignore_index=True)
    return out[['jugador', 'nombre', 'puesto', 'minutos', 'puntos', 'posicion', 'n_grupo', 'cobertura']]


def perfiles(d: datos.Datos, jugadores: pd.Series) -> pd.DataFrame:
    liga, temp = LIGA[d.proveedor]
    p = d.perfiles[(d.perfiles.liga == liga) & (d.perfiles.temporada == temp)]
    filas = []
    for puesto in p.puesto.unique():
        for perfil, nombre in datos.perfiles_de(puesto).items():
            r = datos.ranking(d, liga, temp, puesto, perfil)
            r = r.assign(perfil=nombre, n_grupo=len(r), proveedor=d.proveedor)
            filas.append(r[r.jugador.isin(jugadores)][['proveedor', 'jugador', 'puesto', 'perfil', 'puntos',
                                                       'posicion', 'n_grupo']])
    return pd.concat(filas, ignore_index=True)


def criterios(d: datos.Datos, jugador: str, puesto: str) -> pd.DataFrame:
    liga, temp = LIGA[d.proveedor]
    c = datos.ficha_criterios(d, jugador, liga, temp, perfil_defecto(puesto))
    return c[['criterio_id', 'criterio', 'peso_club', 'score', 'estado']]


def construir() -> dict[str, pd.DataFrame]:
    sics, wy = datos.cargar('sics'), datos.cargar('wyscout')
    m = datos.maestra()
    # El equipo de la Cato EN LA SERIE A, del CSV de temporada: en processed/ el
    # equipo es el de más minutos en todas las ligas, y para los que juegan sobre
    # todo en el filial (San Antonio, Serie B) sale San Antonio. Ojo también con
    # "UNIVERSIDAD CATOLICA" de Chile, que en SICS se llama igual.
    ts = parsear_temporada(obtener('sics_csv', str(CSV_SICS)))
    cato = set(ts[(ts.equipo == EQUIPO_SICS) & ~ts.sin_minutos].jugador_id)
    s = plantel(sics, lambda j: j in cato)
    w = plantel(wy, lambda j: j.startswith(EQUIPO_WY + '/') or j.startswith(EQUIPO_WY + ' U'))
    # enlace: Wyscout → SICS por la tabla maestra (solo enlaces auto/manual)
    ok = m[m.metodo.isin(['auto', 'manual'])].set_index('jugador_wyscout').sics_id.astype(str)
    w['sics'] = w.jugador.map(ok)
    r = s.add_suffix('_sics').merge(w.add_suffix('_wy'), left_on='jugador_sics', right_on='sics_wy', how='outer')
    r['nombre'] = r.nombre_sics.fillna(r.nombre_wy)
    r['puesto'] = r.puesto_sics.fillna(r.puesto_wy)
    r['_o'] = r.puesto.map({p: i for i, p in enumerate(ORDEN)})
    r = r.sort_values(['_o', 'puntos_sics', 'puntos_wy'], ascending=[True, False, False]).reset_index(drop=True)

    resumen = pd.DataFrame({
        'Jugador': r.nombre,
        'Puesto (SICS)': r.puesto_sics, 'Min. SICS': r.minutos_sics.round(),
        'Puntos SICS': r.puntos_sics.round(1),
        'Posición SICS': [f'{int(p)} de {int(n)}' if pd.notna(p) else '' for p, n in zip(r.posicion_sics, r.n_grupo_sics)],
        'Cobertura SICS': r.cobertura_sics.round(2),
        'Puesto (Wyscout)': r.puesto_wy, 'Min. Wyscout': r.minutos_wy.round(),
        'Puntos Wyscout': r.puntos_wy.round(1),
        'Posición Wyscout': [f'{int(p)} de {int(n)}' if pd.notna(p) else '' for p, n in zip(r.posicion_wy, r.n_grupo_wy)],
        'Cobertura Wyscout': r.cobertura_wy.round(2),
        'Nota': [nota(a, b, pa, pb) for a, b, pa, pb in zip(r.jugador_sics, r.jugador_wy, r.puesto_sics, r.puesto_wy)],
    })

    per = pd.concat([perfiles(sics, s.jugador), perfiles(wy, w.jugador)], ignore_index=True)
    nombres = pd.concat([s.set_index('jugador').nombre, w.set_index('jugador').nombre])
    per.insert(1, 'Jugador', per.jugador.map(nombres))
    per['Posición'] = [f'{int(p)} de {int(n)}' for p, n in zip(per.posicion, per.n_grupo)]
    per = per.drop(columns=['jugador', 'posicion', 'n_grupo']).rename(columns={
        'proveedor': 'Proveedor', 'puesto': 'Puesto', 'perfil': 'Perfil', 'puntos': 'Puntos'})
    per['Puntos'] = per.Puntos.round(1)

    crit, sesion = [], []
    for x in r.itertuples():
        cs = criterios(sics, x.jugador_sics, x.puesto_sics) if pd.notna(x.jugador_sics) else None
        cw = criterios(wy, x.jugador_wy, x.puesto_wy) if pd.notna(x.jugador_wy) else None
        base = cs if cs is not None else cw
        t = base[['criterio_id', 'criterio', 'peso_club']].copy()
        t['score_sics'] = t.criterio_id.map(cs.set_index('criterio_id').score) if cs is not None else None
        t['estado_sics'] = t.criterio_id.map(cs.set_index('criterio_id').estado) if cs is not None else None
        t['score_wy'] = t.criterio_id.map(cw.set_index('criterio_id').score) if cw is not None else None
        t['estado_wy'] = t.criterio_id.map(cw.set_index('criterio_id').estado) if cw is not None else None
        t.insert(0, 'Jugador', x.nombre)
        t.insert(1, 'Puesto', x.puesto)
        crit.append(t)
        # para la sesión: con SICS si lo hay (mide más criterios, §4.10), si no con Wyscout
        prov, cc = ('SICS', cs) if cs is not None else ('Wyscout', cw)
        med = cc[cc.estado == 'medido'].sort_values('score', ascending=False)
        if len(med) >= 2 * TOP:
            fuertes = '; '.join(f'{c} ({s:.0f})' for c, s in zip(med.criterio.head(TOP), med.score.head(TOP)))
            flojos = '; '.join(f'{c} ({s:.0f})' for c, s in zip(med.criterio.tail(TOP)[::-1], med.score.tail(TOP)[::-1]))
            sesion.append({'Jugador': x.nombre, 'Puesto': x.puesto, 'Proveedor': prov,
                           'Sus 3 criterios más altos': fuertes, 'Sus 3 criterios más bajos': flojos,
                           '¿Coincide con lo que ve el cuerpo técnico?': ''})
    crit = pd.concat(crit, ignore_index=True)
    crit['peso_club'] = (crit.peso_club * 100).round(0)
    for c in ('score_sics', 'score_wy'):
        crit[c] = pd.to_numeric(crit[c]).round(0)
    crit = crit.rename(columns={'criterio_id': 'ID', 'criterio': 'Criterio', 'peso_club': 'Peso club (%)',
                                'score_sics': 'Score SICS', 'estado_sics': 'Estado SICS',
                                'score_wy': 'Score Wyscout', 'estado_wy': 'Estado Wyscout'})
    for c in ('Estado SICS', 'Estado Wyscout'):
        crit[c] = crit[c].map(datos.ESTADOS)
    cat = datos.catalogo()['criterios']
    hueco = [{'Proveedor': nombre, 'Puesto': puesto, 'ID': c, 'Criterio': cat[c]['nombre']}
             for nombre, d in (('SICS', sics), ('Wyscout', wy))
             for puesto in ORDEN for c in datos.sin_dato_grupo(d, *LIGA[d.proveedor], puesto)]
    return {'Resumen': resumen, 'Perfiles': per, 'Criterios': crit, 'Para la sesión': pd.DataFrame(sesion),
            'Sin dato en la liga': pd.DataFrame(hueco)}


def nota(js, jw, ps, pw) -> str:
    if pd.isna(js):
        return 'Solo en Wyscout: SICS no lo trae o no se pudo enlazar'
    if pd.isna(jw):
        return 'Solo en SICS'
    if ps != pw:
        return 'Cada proveedor le da un puesto distinto'
    return ''


LEEME = [
    ('Qué es', 'Los jugadores de la Cato puntuados contra toda la Serie A 2026, por puesto y perfil, '
               'con SICS y con Wyscout por separado. Es material para comprobar, con el cuerpo técnico, '
               'si los números cuentan lo mismo que ellos ven en sus propios jugadores (CLAUDE.md §7.3).'),
    ('Puntos', '0-100 dentro del puesto y de la Serie A 2026: 50 es el jugador promedio del puesto, 90 está '
               'en el 10 % superior. No es una nota absoluta. Por defecto es la media de los perfiles del puesto.'),
    ('Posición', 'Lugar en el ranking del puesto en la Serie A 2026, contra todos los jugadores con minutos '
                 '(sin mínimo). Con pocos minutos el score se acerca a 50: el sistema no se fía de muestras chicas.'),
    ('Cobertura', 'Parte del perfil con dato en ese jugador (0 a 1). Lo que falta para TODA la liga '
                  '(hoy, los 15 criterios de SICS que necesitan los JSON) no cuenta aquí: su peso se reparte '
                  'entre los demás criterios, como lo que el proveedor no mide. Están en la hoja '
                  '"Sin dato en la liga".'),
    ('SICS y Wyscout', 'Son dos mediciones independientes, nunca se promedian. Pueden discrepar: miden '
                       'distinto (CLAUDE.md §4.3). Wyscout compara contra su export de liga entera de los últimos '
                       '12 meses (no la temporada), sin los jugadores de menos de 400 minutos y sin 16 columnas '
                       '(despejes, balones perdidos y recuperados…): esos criterios se miden con menos '
                       'indicadores. SICS compara contra todos los que jugaron la temporada 2026.'),
    ('Lo que estos números no ven', 'Coordinación de línea, retornos, jugar en el sitio, vigilancias y '
                                    'velocidad no los mide ningún proveedor de eventos: son del ojeador.'),
    ('Limitaciones conocidas', 'SICS no tiene posición de interior: no hay "2 altura" en SICS, va a Mediocentro. '
                               'SICS no trae a F. Martínez. Las tablas de puesto están pendientes de validar '
                               'por el club.'),
    ('Qué se pide', 'En la hoja "Para la sesión", marcar si los criterios más altos y más bajos de cada jugador '
                    'coinciden con lo que ve el cuerpo técnico, y anotar los que no.'),
]


def escribir(hojas: dict[str, pd.DataFrame], version: str) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Léeme'
    ws.append(['Plantel de la Cato · Serie A 2026'])
    ws['A1'].font = Font(bold=True, size=14)
    ws.append([f'Generado por analysis/gen_informe_cato.py · versión de config {version}'])
    ws['A2'].font = GRIS
    ws.append([])
    for k, v in LEEME:
        ws.append([k, v])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        ws.cell(ws.max_row, 2).alignment = Alignment(wrap_text=True, vertical='top')
    ws.column_dimensions['A'].width = 26
    ws.column_dimensions['B'].width = 110
    for nombre, df in hojas.items():
        ws = wb.create_sheet(nombre)
        ws.append(list(df.columns))
        for c in ws[1]:
            c.font, c.fill = CAB, FONDO
        for fila in df.itertuples(index=False):
            ws.append([None if pd.isna(v) else v for v in fila])
        for i, col in enumerate(df.columns, 1):
            largo = max([len(str(col))] + [len(str(v)) for v in df[col].head(200)])
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, largo + 2), 70)
        ws.freeze_panes = 'B2'
    wb.save(OUT)


def main():
    hojas = construir()
    escribir(hojas, datos.manifiesto().get('version_config', '?'))
    r = hojas['Resumen']
    print(f'{OUT.relative_to(RAIZ)}: {len(r)} jugadores · con SICS {r["Puntos SICS"].notna().sum()} · '
          f'con Wyscout {r["Puntos Wyscout"].notna().sum()} · en los dos '
          f'{(r["Puntos SICS"].notna() & r["Puntos Wyscout"].notna()).sum()}')


if __name__ == '__main__':
    main()
