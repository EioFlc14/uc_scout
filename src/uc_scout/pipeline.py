"""Pipeline en lote: data/raw/<proveedor>/ → scores en data/processed/ (§5.13, §8).

Recorre todo lo descargado de cada proveedor, arma la tabla jugador × partido,
la agrega por temporada y la puntúa con el motor. El dashboard solo lee lo que
esto escribe: no recalcula nada (§5.13).

SICS. Dos tipos de descarga, que pueden convivir en data/raw/sics/ (§8):

    sics_json_<liga>_<temporada>_<partido_id>.json         eventing de un partido
    sics_csv_<liga>_<temporada>_<partido_id>[_<…>].csv     CSV de ese partido
    sics_temporada_<liga>_<temporada>_<…>.csv              CSV de liga entera, con los
                                                           totales de temporada (en la
                                                           liga, guiones por espacios)

Por liga × temporada, si hay CSV de TEMPORADA, esa es la base: trae a todos los
jugadores de la liga. Los JSON de esa liga no se suman encima (contarían dos
veces); solo aportan las métricas derivadas (config/derivadas_sics.yaml), que el
CSV no tiene, y solo a quien sus JSON le cubren casi toda la temporada
(`cobertura_json_temporada`). Si no, esas métricas quedan nulas y los criterios
que las usan, sin dato. Una liga que solo tiene JSON se procesa partido a partido.

Los JSON y los CSV de partido se emparejan por el id de partido del nombre:

Puede haber más de un CSV por partido (uno por equipo): se concatenan. Un JSON
sin CSV se procesa igual: el puesto sale del sistema y la casilla del JSON
(§7.2 punto 18), pero faltan las métricas de modelo (xG, xT…), los toques y el
año de nacimiento, que solo trae el CSV. Un nombre que no sigue la convención se
toma como id el nombre entero, y solo se empareja si coincide exacto.

Wyscout. Un .xlsx por jugador, sueltos o en subcarpetas (una por equipo
descargado); temporada = año de la fecha del partido. La clave es `jugador_id`
(subcarpeta/nombre): dos jugadores distintos pueden compartir nombre de archivo.
Y el export de LIGA ENTERA, en data/raw/wyscout_liga/ (§7.2 punto 23): como el CSV
de temporada de SICS, si existe para una liga × temporada es la base, y los
exports por jugador de esa liga × temporada no se suman encima. Los demás
(otras temporadas y competiciones de su carrera) siguen igual.

Salida, una tabla por proveedor y nivel, más un manifiesto:

    <proveedor>_indicadores.parquet  _criterios.parquet  _perfiles.parquet
    <proveedor>_jugadores.parquet    nombre, equipo, año de nacimiento
    <proveedor>_temporada.parquet    minutos, partidos y puesto de temporada
    <proveedor>_partidos.parquet     jugador × partido con las columnas crudas que
                                     usan los indicadores: trazabilidad (§5.15)
    maestra.parquet                  enlace SICS id ↔ nombre Wyscout (§4.6), si hay
                                     datos de los dos proveedores
    manifiesto.json                  qué se procesó, con qué config, si es sintético

Uso:  uv run python -m uc_scout.pipeline [--raw DIR] [--salida DIR] [--umbral MIN]
"""
import argparse
import datetime
import json
from pathlib import Path

import pandas as pd

from uc_scout import maestra, puestos
from uc_scout.ingest import fuente
from uc_scout.ingest.sics_csv import parsear as parsear_csv, parsear_temporada
from uc_scout.ingest.sics_json import parsear as parsear_json
from uc_scout.ingest.wyscout_liga import combinar as combinar_wy_liga, parsear as parsear_wy_liga
from uc_scout.ingest.wyscout_xlsx import equipo_por_temporada, parsear as parsear_wy
from uc_scout.metrics import derivadas
from uc_scout.metrics.tabla_sics import tabla_partido
from uc_scout.rutas import PROCESSED, RAW
from uc_scout.scoring import contexto
from uc_scout.scoring.motor import Resultado, _yaml, columnas_usadas, puntuar, temporada, version_config


def id_partido(nombre: str) -> str:
    """Quinto campo de `{proveedor}_{tipo}_{liga}_{temporada}_{id}…`, o el nombre entero."""
    partes = Path(nombre).stem.split('_')
    return partes[4] if len(partes) >= 5 else Path(nombre).stem


def emparejar(jsons: list[str], csvs: list[str]) -> dict[str, list[str]]:
    por_id: dict[str, list[str]] = {}
    for c in csvs:
        por_id.setdefault(id_partido(c), []).append(c)
    return {j: sorted(por_id.get(id_partido(j), [])) for j in jsons}


def tipo_archivo(nombre: str) -> str:
    """Segundo campo de la convención de §8 (`json`, `csv`, `temporada`); '' si no la sigue."""
    partes = Path(nombre).stem.split('_')
    return partes[1] if len(partes) >= 5 or (len(partes) >= 4 and partes[1] == 'temporada') else ''


def tabla_sics(carpeta: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict, dict]:
    """Tabla jugador × partido, jugadores, resumen, y lo que la tabla maestra
    necesita (partidos y alineaciones), en `para_maestra`."""
    cols = columnas_usadas(_yaml('indicadores_sics.yaml'))
    fj, fc = fuente('sics', carpeta=carpeta), fuente('sics_csv', carpeta=carpeta)
    pares = emparejar(fj.listar(), [c for c in fc.listar() if tipo_archivo(c) != 'temporada'])
    partidos, jugadores, cabeceras, alineaciones = [], [], [], []
    for js, csvs in pares.items():
        p = parsear_json(fj.obtener(js))
        cabeceras.append({k: p.partido[k] for k in ('partido_id', 'fecha', 'local', 'visitante')})
        alineaciones.append(p.alineaciones)
        csv = pd.concat([parsear_csv(fc.obtener(c)) for c in csvs]) if csvs else None
        t = tabla_partido(p, csv, cols)
        t['partido_id'] = p.partido['partido_id']
        partidos.append(t)
        j = t[['jugador_id', 'nombre_sics', 'apellido', 'nombre', 'equipo', 'fecha']].rename(
            columns={'nombre': 'nombre_pila'}).rename(columns={'nombre_sics': 'nombre'})
        if csv is not None and 'anio_nacimiento' in csv:
            j['anio_nacimiento'] = j.nombre.map(csv.drop_duplicates('jugador').set_index('jugador').anio_nacimiento)
        jugadores.append(j)
    if not partidos:
        return pd.DataFrame(), pd.DataFrame(), {'partidos': 0}, {}
    tabla = pd.concat(partidos, ignore_index=True)
    jug = (pd.concat(jugadores).sort_values('fecha')
           .groupby('jugador_id').last().reset_index().drop(columns='fecha'))
    info = {'partidos': len(pares), 'con_csv': sum(bool(c) for c in pares.values()),
            'sin_csv': [j for j, c in pares.items() if not c],
            'origen_puesto': tabla.origen_puesto.fillna('sin puesto').value_counts().to_dict()}
    return tabla, jug, info, {'partidos': pd.DataFrame(cabeceras), 'alineaciones': pd.concat(alineaciones)}


def tabla_sics_temporada(carpeta: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Filas de los CSV de temporada (una por jugador × equipo), sus jugadores y un resumen.

    Incluye las filas `sin_minutos` (traspasos, ver sics_csv): la tabla maestra las
    usa; el scoring y la trazabilidad las descartan."""
    fc = fuente('sics_csv', carpeta=carpeta)
    archivos = [c for c in fc.listar() if tipo_archivo(c) == 'temporada']
    if not archivos:
        return pd.DataFrame(), pd.DataFrame(), {}
    partes, info = [], {}
    for a in archivos:
        d = parsear_temporada(fc.obtener(a))
        d['puesto'] = puestos.puesto_sics_csv(d)
        con = d[~d.sin_minutos]
        info[a] = {'liga': d.liga.iloc[0], 'temporada': d.temporada.iloc[0], 'filas': len(con),
                   'filas_sin_minutos': int(d.sin_minutos.sum()), 'sin_puesto': int(con.puesto.isna().sum()), 'columnas_sin_dato': d.attrs['columnas_sin_dato']}
        partes.append(d)
    ts = pd.concat(partes, ignore_index=True)
    # nombre, equipo y nacimiento: los de la fila con más minutos (el equipo actual si lo traspasaron)
    jug = ts[~ts.sin_minutos].sort_values('minutos').groupby('jugador_id').last().reset_index()[
        ['jugador_id', 'jugador', 'equipo', 'anio_nacimiento']].rename(columns={'jugador': 'nombre'})
    # apellido y nombre de pila solo cuando no hay ambigüedad: "LONDONO AZARIAS"
    dos = jug.nombre.str.split().str.len() == 2
    jug['apellido'] = jug.nombre.str.split().str[0].where(dos)
    jug['nombre_pila'] = jug.nombre.str.split().str[1].where(dos)
    return ts, jug, info


def _derivadas_en_temporada(t: pd.DataFrame, ts: pd.DataFrame, tabla: pd.DataFrame,
                            deriv: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Pone en cada fila de temporada las derivadas de sus JSON, si cubren su temporada.

    El enlace JSON → CSV es por nombre (apellido + nombre del JSON = jugador del CSV,
    §4.6) dentro de la misma liga y temporada; un nombre que da dos claves no se enlaza.
    Devuelve la tabla y las filas de partido usadas (para la trazabilidad).
    """
    t = t.copy()
    t[deriv] = float('nan')
    vacio = tabla.iloc[:0]
    if not len(tabla) or not deriv:
        return t, vacio
    minimo = derivadas.config()['parametros']['cobertura_json_temporada']
    claves = ts.drop_duplicates(['liga', 'temporada', 'jugador', 'jugador_id'])
    unicas = claves.groupby(['liga', 'temporada', 'jugador']).jugador_id.agg(lambda s: s.iloc[0] if len(s) == 1 else None)
    js = tabla.assign(clave=[unicas.get((l, tp, n)) for l, tp, n in
                             zip(tabla.competicion, tabla.temporada.astype(str), tabla.nombre_sics)])
    js = js[js.clave.notna()]
    if not len(js):
        return t, vacio
    suma = js.groupby(['clave', 'competicion', 'temporada'])[deriv + ['minutos']].sum()
    suma.index = suma.index.set_names(['jugador', 'liga', 'temporada'])
    suma = suma.reset_index().astype({'temporada': str})
    m = t[['jugador', 'liga', 'temporada', 'minutos']].merge(suma, on=['jugador', 'liga', 'temporada'],
                                                             how='left', suffixes=('', '_json'))
    ok = (m.minutos_json >= minimo * m.minutos).to_numpy()
    t.loc[ok, deriv] = m.loc[ok, deriv].to_numpy()
    usados = set(zip(m.jugador[ok], m.liga[ok], m.temporada[ok]))
    filas = js[[(c, l, str(tp)) in usados for c, l, tp in zip(js.clave, js.competicion, js.temporada)]]
    return t, filas


def juntar_torneos(ts: pd.DataFrame) -> pd.DataFrame:
    """Los torneos de un año (`2026-Apertura`, `2026-Clausura`…) pasan a una sola
    temporada `2026`; el torneo queda en `torneo`. La suma la hace `temporada()`,
    que ya agrega las filas de un jugador × liga × temporada (config/temporada_sics.yaml)."""
    return ts.assign(torneo=ts.temporada.astype(str),
                     temporada=ts.temporada.astype(str).str.split('-').str[0])


def puntuar_sics(tabla: pd.DataFrame, umbral: float | None, ts: pd.DataFrame | None = None
                 ) -> tuple[Resultado, pd.DataFrame, dict]:
    """Puntúa SICS. Devuelve el resultado, la tabla de temporada y la parte de
    cada liga × temporada que salió de cada tipo de dato."""
    cols = columnas_usadas(_yaml('indicadores_sics.yaml'))
    ts = pd.DataFrame() if ts is None else ts
    if len(ts):
        ts = ts[~ts.sin_minutos]
    con_temp = set(zip(ts.liga, ts.temporada)) if len(ts) else set()
    partes, info = [], {'derivadas_desde_json': {}}
    if len(tabla):
        en = [(c, str(tp)) in con_temp for c, tp in zip(tabla.competicion, tabla.temporada)]
        solo_json = tabla[[not e for e in en]]
        if len(solo_json):
            partes.append(temporada(solo_json, 'jugador_id', 'competicion', 'temporada', cols))
    filas_json = pd.DataFrame()
    if len(ts):
        deriv = sorted(cols & set(derivadas.nombres()))
        t = temporada(ts.drop(columns=['jugador']).rename(columns={'jugador_id': 'jugador'}),
                      'jugador', 'liga', 'temporada', cols - set(deriv))
        t['partidos'] = float('nan')           # el CSV de temporada no lo dice
        sub = tabla[en] if len(tabla) else tabla
        t, filas_json = _derivadas_en_temporada(t, ts, sub, deriv)
        for (lg, tp), g in t.groupby(['liga', 'temporada']):
            info['derivadas_desde_json'][f'{lg} {tp}'] = int(g[deriv].notna().all(axis=1).sum()) if deriv else 0
        partes.append(t)
    temp = pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()
    info['filas_json_derivadas'] = filas_json
    if len(temp):     # solo las ligas a las que el club dio peso (pesos_contexto.yaml)
        temp = temp[contexto.en_alcance(temp.liga, 'sics')].reset_index(drop=True)
    return puntuar(temp, 'sics', umbral), temp, info


def tabla_wyscout(carpeta: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    f = fuente('wyscout', carpeta=carpeta)
    archivos = f.listar()
    if not archivos:
        return pd.DataFrame(), pd.DataFrame(), {'jugadores': 0}
    # Un export con otra plantilla (la de arquero de Wyscout trae otras columnas) se
    # deja fuera y se reporta: no tumba al resto.
    partes, fuera = [], {}
    for a in archivos:
        try:
            partes.append(parsear_wy(f.obtener(a)))
        except ValueError as e:
            fuera[a] = str(e)
    wy = pd.concat(partes, ignore_index=True)
    wy['temporada'] = wy.fecha.dt.year.astype(str)
    # equipo de su temporada más reciente; si jugó varias competiciones, la de más partidos
    eq = equipo_por_temporada(wy).sort_values(['temporada', 'partidos']).drop_duplicates('jugador_id', keep='last')
    jug = wy[['jugador_id', 'jugador_wyscout']].drop_duplicates('jugador_id') \
        .rename(columns={'jugador_wyscout': 'nombre'}) \
        .merge(eq[['jugador_id', 'equipo']], on='jugador_id', how='left')
    return wy, jug, {'jugadores': len(archivos) - len(fuera), 'descartados': fuera}


def tabla_wyscout_liga(carpeta: Path) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """Filas de los exports de liga entera (una por jugador × liga × temporada), y
    aparte las que Wyscout dejó sin métricas (< 400'), solo por sus datos de mercado."""
    f = fuente('wyscout_liga', carpeta=carpeta)
    archivos = f.listar()
    if not archivos:
        return pd.DataFrame(), {}, pd.DataFrame()
    partes = [parsear_wy_liga(f.obtener(a)) for a in archivos]
    wl, resumen, sin_metricas = combinar_wy_liga(partes, con_sin_metricas=True)
    info = {a: {'liga': p.liga.iloc[0], 'temporada': p.temporada.iloc[0], 'corte': p.corte.iloc[0],
                'filas': len(p)} for a, p in zip(archivos, partes)}
    info['_combinado'] = resumen
    return wl, info, sin_metricas


def mercado_wyscout(w: pd.DataFrame) -> pd.DataFrame:
    """Jugadores del export de liga con sus datos de mercado (no puntúan; son filtros
    del dashboard, §5.9). Wyscout pone 0 de valor cuando no lo conoce, y 'unknown'
    de pie: los dos pasan a nulo."""
    j = w.drop_duplicates('jugador_id').rename(columns={'jugador_wyscout': 'nombre'})
    out = j[['jugador_id', 'nombre', 'equipo', 'liga_actual']].copy()
    num = lambda c: pd.to_numeric(j[c], errors='coerce') if c in j else float('nan')   # noqa: E731
    out['edad'] = num('edad')
    out['valor_eur'] = num('valor_eur')
    out.loc[out.valor_eur <= 0, 'valor_eur'] = float('nan')
    out['contrato_hasta'] = pd.to_datetime(j['contrato_hasta'], errors='coerce') if 'contrato_hasta' in j else pd.NaT
    pie = j['pie'].astype('string').str.strip().str.lower() if 'pie' in j else pd.NA
    out['pie'] = pie.where(~pie.isin(['unknown', '', 'nan'])) if 'pie' in j else pd.NA
    out['cedido'] = j['cedido'].astype('string').str.strip().str.lower().eq('si') if 'cedido' in j else pd.NA
    return out


def puntuar_wyscout(wy: pd.DataFrame, umbral: float | None,
                    wl: pd.DataFrame | None = None) -> tuple[Resultado, pd.DataFrame]:
    cols = columnas_usadas(_yaml('indicadores_wyscout.yaml'))
    claves = ['jugador_id', 'competicion', 'temporada']
    partes = []
    if len(wy):
        mp = puestos.minutos_por_puesto_wyscout(wy, claves)
        partes.append(temporada(wy, *claves, cols, minutos_puesto=mp))
    if wl is not None and len(wl):
        # la liga entera manda en su liga × temporada: lo de los exports por jugador sale
        con_liga = set(zip(wl.liga, wl.temporada))
        if partes:
            t = partes[0]
            partes[0] = t[[(l, str(tp)) not in con_liga for l, tp in zip(t.liga, t.temporada)]]
        w = wl[wl.minutos > 0].rename(columns={'liga': 'competicion'})
        mp = puestos.minutos_por_puesto_wyscout(w, claves)
        tl = temporada(w.assign(**{c: w.get(c, float('nan')) for c in cols - set(w)}),
                       *claves, cols, minutos_puesto=mp)
        tl['partidos'] = w.set_index(claves).partidos.reindex(
            pd.MultiIndex.from_frame(tl[['jugador', 'liga', 'temporada']])).to_numpy()
        partes.append(tl)
    t = pd.concat(partes, ignore_index=True)
    t = t[contexto.en_alcance(t.liga, 'wyscout')].reset_index(drop=True)   # pesos_contexto.yaml
    return puntuar(t, 'wyscout', umbral), t


TEMPORADA = ['jugador', 'liga', 'temporada', 'puesto', 'cuota_puesto', 'minutos', 'partidos']
# Columnas de contexto de la tabla por partido; el resto son las métricas.
PARTIDO = ['jugador', 'liga', 'temporada', 'partido', 'fecha', 'minutos', 'puesto', 'origen_puesto']


def por_partido(df: pd.DataFrame, jugador: str, liga: str, etiqueta: pd.Series, cols: set[str]) -> pd.DataFrame:
    """Tabla jugador × partido con nombres comunes a los proveedores."""
    out = pd.DataFrame({'jugador': df[jugador].astype(str), 'liga': df[liga], 'temporada': df.temporada.astype(str),
                        'partido': etiqueta.astype(str), 'fecha': df.get('fecha'), 'minutos': df.minutos,
                        'puesto': df.get('puesto'), 'origen_puesto': df.get('origen_puesto')})
    metr = df[sorted(cols & set(df.columns))].apply(pd.to_numeric, errors='coerce')
    return pd.concat([out, metr], axis=1)


def escribir(salida: Path, proveedor: str, r: Resultado, jugadores: pd.DataFrame,
             temp: pd.DataFrame, partidos: pd.DataFrame) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    r.indicadores.to_parquet(salida / f'{proveedor}_indicadores.parquet', index=False)
    r.criterios.to_parquet(salida / f'{proveedor}_criterios.parquet', index=False)
    r.perfiles.to_parquet(salida / f'{proveedor}_perfiles.parquet', index=False)
    jugadores.astype({'jugador_id': str}).to_parquet(salida / f'{proveedor}_jugadores.parquet', index=False)
    t = temp[[c for c in TEMPORADA if c in temp]].astype({'jugador': str})
    t.to_parquet(salida / f'{proveedor}_temporada.parquet', index=False)
    partidos.to_parquet(salida / f'{proveedor}_partidos.parquet', index=False)


def guardar_maestra(salida: Path, m: pd.DataFrame) -> None:
    """Ids como texto, igual que en las demás tablas de processed/."""
    m = m.assign(sics_id=m.sics_id.astype('string'), jugador_wyscout=m.jugador_wyscout.astype('string'))
    m[['jugador_wyscout', 'sics_id', 'metodo', 'evidencia']].to_parquet(salida / 'maestra.parquet', index=False)


def ejecutar(raw: Path = RAW, salida: Path = PROCESSED, umbral: float | None = None) -> dict:
    man = {'generado': datetime.datetime.now().isoformat(timespec='seconds'),
           'version_config': version_config(), 'sintetico': False, 'raw': str(raw), 'proveedores': {}}
    tabla, jug, info, para_maestra = tabla_sics(raw / 'sics')
    ts, jug_t, info_t = tabla_sics_temporada(raw / 'sics')
    if info_t:
        info['csv_temporada'] = info_t
    ts_torneos = None
    if len(ts) and _yaml('temporada_sics.yaml').get('juntar_torneos'):
        ts_torneos, ts = ts, juntar_torneos(ts)
        info['torneos_juntados'] = sorted({f'{l} {t}' for l, t in zip(ts_torneos.liga, ts_torneos.temporada)
                                           if '-' in str(t)})
    if len(tabla) or len(ts):
        r, t, extra = puntuar_sics(tabla, umbral, ts)
        filas_json = extra.pop('filas_json_derivadas')
        info.update(extra)
        cols = columnas_usadas(_yaml('indicadores_sics.yaml'))
        con_temp = set(zip(ts.liga, ts.temporada)) if len(ts) else set()
        traza = []
        if len(tabla):
            solo = tabla[[(c, str(tp)) not in con_temp for c, tp in zip(tabla.competicion, tabla.temporada)]]
            etiqueta = solo.partido_id.astype(str) + ' · ' + solo.equipo.astype(str)
            traza.append(por_partido(solo, 'jugador_id', 'competicion', etiqueta, cols))
        if len(ts):
            tc = ts[~ts.sin_minutos]
            torneo = tc.torneo.astype(str) if 'torneo' in tc else pd.Series('temporada completa', index=tc.index)
            traza.append(por_partido(tc, 'jugador_id', 'liga', torneo + ' · ' + tc.equipo.astype(str), cols))
        if len(filas_json):
            # solo las derivadas: lo demás ya está en la fila de temporada; sin minutos, para no contarlos dos veces
            deriv = cols & set(derivadas.nombres())
            fj = filas_json.assign(jugador_id=filas_json.clave, minutos=float('nan'))
            traza.append(por_partido(fj, 'jugador_id', 'competicion',
                                     fj.partido_id.astype(str) + ' · ' + fj.equipo.astype(str) + ' (solo derivadas)', deriv))
        jug_todos = pd.concat([j for j in (jug, jug_t) if len(j)], ignore_index=True)
        traza = [x[contexto.en_alcance(x.liga, 'sics')] for x in traza]   # solo ligas con peso
        escribir(salida, 'sics', r, jug_todos, t, pd.concat(traza, ignore_index=True))
        info['evaluables'] = int(r.criterios.jugador.nunique()) if len(r.criterios) else 0
        if ts_torneos is not None:      # solo para el ML: pares "mismo jugador, otro torneo"
            rt, _, _ = puntuar_sics(pd.DataFrame(), umbral, ts_torneos)
            rt.indicadores.to_parquet(salida / 'sics_indicadores_torneos.parquet', index=False)
    man['proveedores']['sics'] = info
    wy, jug, info = tabla_wyscout(raw / 'wyscout')
    wl, info_l, wl_sin = tabla_wyscout_liga(raw / 'wyscout_liga')
    if info_l:
        info['export_liga'] = info_l
    if len(wy) or len(wl):
        r, t = puntuar_wyscout(wy, umbral, wl)
        cols = columnas_usadas(_yaml('indicadores_wyscout.yaml'))
        traza, jugs = [], [jug] if len(jug) else []
        if len(wy):
            con_liga = set(zip(wl.liga, wl.temporada)) if len(wl) else set()
            solo = wy[[(c, tp) not in con_liga for c, tp in zip(wy.competicion, wy.temporada)]]
            traza.append(por_partido(solo.assign(puesto=solo.posicion), 'jugador_id', 'competicion',
                                     solo.local + ' - ' + solo.visitante, cols))
        if len(wl):
            w = wl[wl.minutos > 0]
            traza.append(por_partido(w.assign(puesto=w.posicion), 'jugador_id', 'liga',
                                     'temporada completa (export de liga, corte ' + w.corte.astype(str) + ') · '
                                     + w.equipo, cols & set(w.columns)))
            # también los que no se puntúan (< 400'): sus datos de mercado sirven de filtro,
            # y en SICS, donde sí tienen score, llegan por la tabla maestra
            jugs.append(mercado_wyscout(pd.concat([w, wl_sin], ignore_index=True)))
        traza = [x[contexto.en_alcance(x.liga, 'wyscout')] for x in traza]   # solo ligas con peso
        escribir(salida, 'wyscout', r, pd.concat(jugs, ignore_index=True), t, pd.concat(traza, ignore_index=True))
        info['evaluables'] = int(r.criterios.jugador.nunique()) if len(r.criterios) else 0
    man['proveedores']['wyscout'] = info
    salida.mkdir(parents=True, exist_ok=True)
    if (len(wy) or len(wl)) and (len(tabla) or len(ts)):
        partes = []
        extra = (pd.concat([wl[wl.minutos > 0], wl_sin], ignore_index=True)
                 [['jugador_id', 'jugador_wyscout', 'temporada', 'equipo', 'edad']] if len(wl) else None)
        if len(ts):        # primero: en las ligas con CSV de temporada, los scores van con esa clave
            partes.append(maestra.construir_por_temporada(ts, wy, extra=extra))
        if len(tabla) and len(wy):
            partes.append(maestra.construir(para_maestra['partidos'], para_maestra['alineaciones'], wy))
        m = maestra.combinar(partes)
        guardar_maestra(salida, m)
        man['maestra'] = m.metodo.value_counts().to_dict()
    (salida / 'manifiesto.json').write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    return man


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--raw', type=Path, default=RAW)
    ap.add_argument('--salida', type=Path, default=PROCESSED)
    ap.add_argument('--umbral', type=float, default=None, help='minutos mínimos para entrar al análisis (por defecto, ninguno: config/filtros.yaml)')
    a = ap.parse_args()
    print(json.dumps(ejecutar(a.raw, a.salida, a.umbral), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
