"""Parser del export "Player stats" de Wyscout → tabla jugador × partido (§4.4).

  · encabezados combinados de dos celdas: la 2.ª llega vacía y se nombra con
    config/export_wyscout.yaml, así las columnas son exactamente las que cita
    config/mapeo_wyscout.yaml;
  · la identidad del jugador sale del nombre del archivo
    ("Player stats A. Londoño - Wyscout.xlsx" → "A. Londoño"; el sufijo
    " - Wyscout" puede faltar): no está dentro. Como dos jugadores pueden compartir
    nombre, `jugador_id` le antepone la subcarpeta de descarga, si la hay
    ("Aucas/B. Carabalí"); `jugador_wyscout` es el nombre tal cual;
  · `Posición específica = 0` (apariciones cortas) → nula;
  · `Partido` se separa en local, visitante, goles y sufijo del marcador.

Sin transformar valores: son totales del partido, tal como los da Wyscout.
"""
import re
import sys
from pathlib import Path

import pandas as pd
import yaml

from uc_scout.ingest.base import obtener
from uc_scout.rutas import CONFIG, INTERIM

IDENTIFICACION = {'Partido': 'partido', 'Competition': 'competicion', 'Date': 'fecha',
                  'Posición específica': 'posicion', 'Minutos jugados': 'minutos'}
# " (1)", " (2)": el navegador numera los homónimos de un mismo plantel (dos
# "A. Mina" en Emelec). Es otro jugador: el sufijo va en el id, no en el nombre.
_ARCHIVO = re.compile(r'^Player stats (?P<jugador>.+?)(?: - Wyscout)?(?P<copia> \(\d+\))?\.xlsx$')
# El marcador puede llevar un sufijo, p. ej. "1:1 (P)" o "4:1 (E)". Su significado
# no está documentado por Wyscout en lo que tenemos: se guarda tal cual.
# El marcador puede faltar: hay partidos sin resultado (Binacional - Alianza
# Atlético, Perú 2025, probablemente suspendido). Los goles quedan nulos.
_PARTIDO = re.compile(r'^(?P<local>.+) - (?P<visitante>.+?)(?: (?P<gl>\d+):(?P<gv>\d+)(?: \((?P<sufijo>[^)]+)\))?)?$')


def pares() -> dict[str, list[str]]:
    with open(CONFIG / 'export_wyscout.yaml', encoding='utf-8') as f:
        return yaml.safe_load(f)['pares']


def columnas(encabezado: list, pares: dict[str, list[str]]) -> list[str]:
    """Nombre real de cada columna del export, desdoblando los pares."""
    out = []
    enc = [h.strip() if isinstance(h, str) and h.strip() else None for h in encabezado]
    for i, h in enumerate(enc):
        if h is not None:
            out.append(pares[h][0] if h in pares else h)
        else:
            # 2.ª celda de un par. openpyxl la da como None o como '' según el modo
            previo = enc[i - 1] if i else None
            if previo not in pares:
                raise ValueError(f'columna {i} sin encabezado y sin par conocido')
            out.append(pares[previo][1])
    if len(set(out)) != len(out):
        raise ValueError('nombres de columna repetidos tras desdoblar los pares')
    return out


def parsear(crudo: dict) -> pd.DataFrame:
    m = _ARCHIVO.match(crudo['archivo'])
    if not m:
        raise ValueError(f'nombre de archivo no reconocido: {crudo["archivo"]!r} '
                         '(la identidad del jugador sale de ahí)')
    if m['jugador'].strip().lower() == 'undefined':
        # Wyscout no puso el nombre al descargar: el archivo no dice de quién es
        raise ValueError('archivo "Player stats undefined": Wyscout no dio el nombre del jugador')
    enc, *datos = crudo['filas']
    df = pd.DataFrame(datos, columns=columnas(enc, pares())).rename(columns=IDENTIFICACION)
    df = df.dropna(how='all')

    p = df.partido.str.extract(_PARTIDO)
    if p.local.isna().any():
        raise ValueError(f'partido sin formato "A - B [g:g]": {df.partido[p.local.isna()].tolist()}')
    df.insert(1, 'local', p.local)
    df.insert(2, 'visitante', p.visitante)
    df.insert(3, 'goles_local', pd.to_numeric(p.gl).astype('Int64'))
    df.insert(4, 'goles_visitante', pd.to_numeric(p.gv).astype('Int64'))
    df.insert(5, 'sufijo_marcador', p.sufijo)
    df['fecha'] = pd.to_datetime(df.fecha)
    df['posicion'] = df.posicion.where(df.posicion.astype(str) != '0')
    jugador = ' '.join(m['jugador'].split())
    unico = jugador + (m['copia'] or '')
    carpeta = crudo.get('carpeta') or ''
    df.insert(0, 'jugador_id', f'{carpeta}/{unico}' if carpeta else unico)
    df.insert(1, 'jugador_wyscout', jugador)
    df.insert(2, 'archivo', crudo['archivo'])
    df.insert(3, 'carpeta', carpeta)
    return df.reset_index(drop=True)


def equipo_por_temporada(df: pd.DataFrame, claves=('jugador_id', 'competicion', 'temporada')) -> pd.DataFrame:
    """Equipo del jugador en cada competición y temporada.

    El export no lo dice: es el que aparece en más de sus partidos, local o
    visitante (el rival cambia cada fecha; su equipo, no). `cuota` es la parte de
    sus partidos donde aparece: menos de 1 si cambió de equipo dentro de la temporada.
    """
    claves = list(claves)
    largo = pd.concat([df[claves + ['local']].rename(columns={'local': 'equipo'}),
                       df[claves + ['visitante']].rename(columns={'visitante': 'equipo'})])
    n = df.groupby(claves).size().rename('partidos')
    c = largo.groupby(claves + ['equipo']).size().rename('n').reset_index() \
        .sort_values('n', ascending=False).drop_duplicates(claves)
    c = c.join(n, on=claves)
    c['cuota'] = c.n / c.partidos
    return c.drop(columns='n').reset_index(drop=True)


def guardar(df: pd.DataFrame, carpeta: Path = INTERIM / 'wyscout') -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / (Path(df.archivo.iloc[0]).stem + '.parquet')
    df.to_parquet(ruta, index=False)
    return ruta


if __name__ == '__main__':
    # python -m uc_scout.ingest.wyscout_xlsx <ruta_o_nombre.xlsx> [...]
    for ref in sys.argv[1:]:
        print(guardar(parsear(obtener('wyscout', ref))))
