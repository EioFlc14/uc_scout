"""Pipeline en lote: data/raw/<proveedor>/ → scores en data/processed/ (§5.13, §8).

Recorre todo lo descargado de cada proveedor, arma la tabla jugador × partido,
la agrega por temporada y la puntúa con el motor. El dashboard solo lee lo que
esto escribe: no recalcula nada (§5.13).

SICS. CSV de temporada de liga entera, uno por torneo (§8):

    sics_temporada_<liga>_<temporada>_<…>.csv    totales de temporada por jugador
                                                 (en la liga, guiones por espacios)

Los torneos de un año se juntan en uno (config/temporada_sics.yaml). Las columnas
que solo daba el JSON de partido (métricas de zona y secuencia, §7.2 punto 14)
quedan sin dato y sus criterios se reparten como hueco de grupo (§5.18). El JSON,
el CSV por partido y su lectura se retiraron el 2026-12-06: no llegaron.

Wyscout. El export de LIGA ENTERA, en data/raw/wyscout_liga/ (§7.2 punto 24): una
fila por jugador con los totales de la temporada, más valor de mercado y contrato.
(El export por jugador, partido a partido, se retiró el 2026-12-06.)

Salida, una tabla por proveedor y nivel, más un manifiesto:

    <proveedor>_indicadores.parquet  _criterios.parquet  _perfiles.parquet
    <proveedor>_jugadores.parquet    nombre, equipo, año de nacimiento
    <proveedor>_temporada.parquet    minutos, partidos y puesto de temporada
    <proveedor>_partidos.parquet     jugador × partido con las columnas crudas que
                                     usan los indicadores: trazabilidad (§5.15)
    maestra.parquet                  enlace SICS id ↔ nombre Wyscout (§4.6), si hay
                                     datos de los dos proveedores
    manifiesto.json                  qué se procesó y con qué config

Uso:  uv run python -m uc_scout.pipeline [--raw DIR] [--salida DIR] [--umbral MIN]
"""
import argparse
import datetime
import json
from pathlib import Path

import pandas as pd

from uc_scout import maestra, puestos
from uc_scout.ingest import fuente
from uc_scout.ingest.sics_csv import parsear_temporada
from uc_scout.ingest.wyscout_liga import combinar as combinar_wy_liga, parsear as parsear_wy_liga
from uc_scout.rutas import PROCESSED, RAW
from uc_scout.scoring import contexto
from uc_scout.scoring.motor import Resultado, _yaml, columnas_usadas, puntuar, temporada, version_config


def tipo_archivo(nombre: str) -> str:
    """Segundo campo de la convención de §8 (`json`, `csv`, `temporada`); '' si no la sigue."""
    partes = Path(nombre).stem.split('_')
    return partes[1] if len(partes) >= 5 or (len(partes) >= 4 and partes[1] == 'temporada') else ''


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


def juntar_torneos(ts: pd.DataFrame) -> pd.DataFrame:
    """Los torneos de un año (`2026-Apertura`, `2026-Clausura`…) pasan a una sola
    temporada `2026`; el torneo queda en `torneo`. La suma la hace `temporada()`,
    que ya agrega las filas de un jugador × liga × temporada (config/temporada_sics.yaml)."""
    return ts.assign(torneo=ts.temporada.astype(str),
                     temporada=ts.temporada.astype(str).str.split('-').str[0])


def puntuar_sics(ts: pd.DataFrame, umbral: float | None) -> tuple[Resultado, pd.DataFrame]:
    """Puntúa SICS desde los CSV de temporada. Devuelve el resultado y la tabla de temporada."""
    cols = columnas_usadas(_yaml('indicadores_sics.yaml'))
    ts = ts[~ts.sin_minutos]
    # Las métricas que solo daba el JSON de partido no están en el CSV: columnas
    # vacías, y sus criterios quedan sin dato en todo el grupo (§5.18).
    faltan = sorted(cols - set(ts.columns))
    t = temporada(ts.drop(columns=['jugador']).rename(columns={'jugador_id': 'jugador'}),
                  'jugador', 'liga', 'temporada', cols - set(faltan))
    t['partidos'] = float('nan')           # el CSV de temporada no lo dice
    t[faltan] = float('nan')
    t = t[contexto.en_alcance(t.liga, 'sics')].reset_index(drop=True)   # solo ligas con peso (pesos_contexto.yaml)
    return puntuar(t, 'sics', umbral), t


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


def puntuar_wyscout(wl: pd.DataFrame, umbral: float | None) -> tuple[Resultado, pd.DataFrame]:
    """Puntúa Wyscout desde el export de liga entera (solo filas con minutos)."""
    cols = columnas_usadas(_yaml('indicadores_wyscout.yaml'))
    claves = ['jugador_id', 'competicion', 'temporada']
    w = wl[wl.minutos > 0].rename(columns={'liga': 'competicion'})
    mp = puestos.minutos_por_puesto_wyscout(w, claves)
    t = temporada(w.assign(**{c: w.get(c, float('nan')) for c in cols - set(w)}),
                  *claves, cols, minutos_puesto=mp)
    t['partidos'] = w.set_index(claves).partidos.reindex(
        pd.MultiIndex.from_frame(t[['jugador', 'liga', 'temporada']])).to_numpy()
    t = t[contexto.en_alcance(t.liga, 'wyscout')].reset_index(drop=True)   # pesos_contexto.yaml
    return puntuar(t, 'wyscout', umbral), t


TEMPORADA = ['jugador', 'liga', 'temporada', 'puesto', 'cuota_puesto', 'minutos', 'partidos']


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
           'version_config': version_config(), 'raw': str(raw), 'proveedores': {}}
    ts, jug_t, info_t = tabla_sics_temporada(raw / 'sics')
    info = {'csv_temporada': info_t} if info_t else {}
    ts_torneos = None
    if len(ts) and _yaml('temporada_sics.yaml').get('juntar_torneos'):
        ts_torneos, ts = ts, juntar_torneos(ts)
        info['torneos_juntados'] = sorted({f'{l} {t}' for l, t in zip(ts_torneos.liga, ts_torneos.temporada)
                                           if '-' in str(t)})
    if len(ts):
        r, t = puntuar_sics(ts, umbral)
        cols = columnas_usadas(_yaml('indicadores_sics.yaml'))
        tc = ts[~ts.sin_minutos]
        torneo = tc.torneo.astype(str) if 'torneo' in tc else pd.Series('temporada completa', index=tc.index)
        traza = por_partido(tc, 'jugador_id', 'liga', torneo + ' · ' + tc.equipo.astype(str), cols)
        traza = traza[contexto.en_alcance(traza.liga, 'sics')]   # solo ligas con peso
        escribir(salida, 'sics', r, jug_t, t, traza.reset_index(drop=True))
        info['evaluables'] = int(r.criterios.jugador.nunique()) if len(r.criterios) else 0
        if ts_torneos is not None:      # solo para el ML: pares "mismo jugador, otro torneo"
            rt, _ = puntuar_sics(ts_torneos, umbral)
            rt.indicadores.to_parquet(salida / 'sics_indicadores_torneos.parquet', index=False)
    man['proveedores']['sics'] = info
    wl, info_l, wl_sin = tabla_wyscout_liga(raw / 'wyscout_liga')
    info = {'export_liga': info_l} if info_l else {}
    if len(wl):
        r, t = puntuar_wyscout(wl, umbral)
        cols = columnas_usadas(_yaml('indicadores_wyscout.yaml'))
        w = wl[wl.minutos > 0]
        traza = por_partido(w.assign(puesto=w.posicion), 'jugador_id', 'liga',
                            'temporada completa (export de liga, corte ' + w.corte.astype(str) + ') · '
                            + w.equipo, cols & set(w.columns))
        traza = traza[contexto.en_alcance(traza.liga, 'wyscout')]   # solo ligas con peso
        # también los que no se puntúan (< 400'): sus datos de mercado sirven de filtro,
        # y en SICS, donde sí tienen score, llegan por la tabla maestra
        jug = mercado_wyscout(pd.concat([w, wl_sin], ignore_index=True))
        escribir(salida, 'wyscout', r, jug, t, traza.reset_index(drop=True))
        info['evaluables'] = int(r.criterios.jugador.nunique()) if len(r.criterios) else 0
    man['proveedores']['wyscout'] = info
    salida.mkdir(parents=True, exist_ok=True)
    if len(wl) and len(ts):
        wyl = pd.concat([wl[wl.minutos > 0], wl_sin], ignore_index=True)[
            ['jugador_id', 'jugador_wyscout', 'temporada', 'equipo', 'edad']]
        m = maestra.construir_por_temporada(ts, wyl)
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
