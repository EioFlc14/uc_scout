"""Pipeline en lote: data/raw/<proveedor>/ → scores en data/processed/ (§5.13, §8).

Recorre todo lo descargado de cada proveedor, arma la tabla jugador × partido,
la agrega por temporada y la puntúa con el motor. El dashboard solo lee lo que
esto escribe: no recalcula nada (§5.13).

SICS. Los JSON y los CSV se emparejan por el id de partido del nombre de archivo,
con la convención de §8:

    sics_json_<liga>_<temporada>_<partido_id>.json
    sics_csv_<liga>_<temporada>_<partido_id>[_<lo que sea>].csv

Puede haber más de un CSV por partido (uno por equipo): se concatenan. Un JSON
sin CSV se procesa igual, pero sus jugadores no tienen puesto (el JSON no lo
trae, §7.2 punto 14) y no se puntúan. Un nombre que no sigue la convención se
toma como id el nombre entero, y solo se empareja si coincide exacto.

Wyscout. Un .xlsx por jugador; temporada = año de la fecha del partido.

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
from uc_scout.ingest.sics_csv import parsear as parsear_csv
from uc_scout.ingest.sics_json import parsear as parsear_json
from uc_scout.ingest.wyscout_xlsx import parsear as parsear_wy
from uc_scout.metrics.tabla_sics import tabla_partido
from uc_scout.rutas import PROCESSED, RAW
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


def tabla_sics(carpeta: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict, dict]:
    """Tabla jugador × partido, jugadores, resumen, y lo que la tabla maestra
    necesita (partidos y alineaciones), en `para_maestra`."""
    cols = columnas_usadas(_yaml('indicadores_sics.yaml'))
    fj, fc = fuente('sics', carpeta=carpeta), fuente('sics_csv', carpeta=carpeta)
    pares = emparejar(fj.listar(), fc.listar())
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


def puntuar_sics(tabla: pd.DataFrame, umbral: float | None) -> tuple[Resultado, pd.DataFrame]:
    cols = columnas_usadas(_yaml('indicadores_sics.yaml'))
    t = temporada(tabla, 'jugador_id', 'competicion', 'temporada', cols)
    return puntuar(t, 'sics', umbral), t


def tabla_wyscout(carpeta: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    f = fuente('wyscout', carpeta=carpeta)
    archivos = f.listar()
    if not archivos:
        return pd.DataFrame(), pd.DataFrame(), {'jugadores': 0}
    wy = pd.concat([parsear_wy(f.obtener(a)) for a in archivos], ignore_index=True)
    wy['temporada'] = wy.fecha.dt.year.astype(str)
    jug = wy[['jugador_wyscout']].drop_duplicates().rename(columns={'jugador_wyscout': 'jugador_id'})
    jug['nombre'] = jug.jugador_id
    return wy, jug, {'jugadores': len(archivos)}


def puntuar_wyscout(wy: pd.DataFrame, umbral: float | None) -> tuple[Resultado, pd.DataFrame]:
    cols = columnas_usadas(_yaml('indicadores_wyscout.yaml'))
    claves = ['jugador_wyscout', 'competicion', 'temporada']
    mp = puestos.minutos_por_puesto_wyscout(wy, claves)
    t = temporada(wy, *claves, cols, minutos_puesto=mp)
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
    if len(tabla):
        r, t = puntuar_sics(tabla, umbral)
        cols = columnas_usadas(_yaml('indicadores_sics.yaml'))
        etiqueta = tabla.partido_id.astype(str) + ' · ' + tabla.equipo.astype(str)
        escribir(salida, 'sics', r, jug, t, por_partido(tabla, 'jugador_id', 'competicion', etiqueta, cols))
        info['evaluables'] = int(r.criterios.jugador.nunique()) if len(r.criterios) else 0
    man['proveedores']['sics'] = info
    wy, jug, info = tabla_wyscout(raw / 'wyscout')
    if len(wy):
        r, t = puntuar_wyscout(wy, umbral)
        cols = columnas_usadas(_yaml('indicadores_wyscout.yaml'))
        etiqueta = wy.local + ' - ' + wy.visitante
        escribir(salida, 'wyscout', r, jug, t,
                 por_partido(wy.assign(puesto=wy.posicion), 'jugador_wyscout', 'competicion', etiqueta, cols))
        info['evaluables'] = int(r.criterios.jugador.nunique()) if len(r.criterios) else 0
    man['proveedores']['wyscout'] = info
    salida.mkdir(parents=True, exist_ok=True)
    if len(tabla) and len(wy):
        m = maestra.construir(para_maestra['partidos'], para_maestra['alineaciones'], wy)
        guardar_maestra(salida, m)
        man['maestra'] = m.metodo.value_counts().to_dict()
    (salida / 'manifiesto.json').write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    return man


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--raw', type=Path, default=RAW)
    ap.add_argument('--salida', type=Path, default=PROCESSED)
    ap.add_argument('--umbral', type=float, default=None, help='minutos mínimos (por defecto, config/filtros.yaml)')
    a = ap.parse_args()
    print(json.dumps(ejecutar(a.raw, a.salida, a.umbral), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
