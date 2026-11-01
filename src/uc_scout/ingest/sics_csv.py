"""Parser del CSV de SICS por partido (§4.5).

  · las columnas 1-3 vienen desalineadas: `Team` trae el macropuesto, `Position`
    la posición detallada y `Detailed position` va vacía. Se renombran a lo que son;
  · métricas numéricas, celdas vacías = 0 (el CSV deja vacío lo que no ocurrió);
  · el año de nacimiento sale de `Citizenship` ("Panama ('01)") — sirve para
    desambiguar identidades (§4.6).

Del CSV se usa lo que el JSON no trae: métricas de modelo (§4.2) y posición
detallada (config/puestos.yaml).
"""
import re

import pandas as pd
import yaml

from uc_scout.rutas import CONFIG

_NAC = re.compile(r"\('(\d{2})\)")
TEXTO = ['jugador', 'macro', 'posicion', 'pie', 'nacionalidad']


def _anio(cit: str | None) -> int | None:
    m = _NAC.search(cit or '')
    if not m:
        return None
    yy = int(m[1])
    return 2000 + yy if yy < 50 else 1900 + yy


def parsear(crudo: dict) -> pd.DataFrame:
    enc, *datos = crudo['filas']
    df = pd.DataFrame(datos, columns=[c.strip() for c in enc])
    if df['Detailed position'].replace('', None).notna().any():
        raise ValueError('`Detailed position` trae datos: el desalineado de §4.5 cambió, revisar')
    df = df.drop(columns='Detailed position').rename(columns={
        'Players': 'jugador', 'Team': 'macro', 'Position': 'posicion',
        'Foot': 'pie', 'Citizenship': 'nacionalidad'})
    df['anio_nacimiento'] = df.nacionalidad.map(_anio).astype('Int64')
    num = df.columns.difference(TEXTO + ['anio_nacimiento'])
    df[num] = df[num].apply(lambda c: pd.to_numeric(c.replace('', None)).fillna(0))
    df[TEXTO] = df[TEXTO].replace('', None)
    return pd.concat([pd.Series(crudo['archivo'], index=df.index, name='archivo'), df], axis=1)


# ---------------------------------------------------------------------------
# CSV de TEMPORADA: el mismo export, pero de una liga entera y con los totales
# de la temporada por jugador (descargas de 2026-10-11: Ecuador A y B, Argentina
# Apertura y Clausura). Mismas 142 columnas que el de partido, con dos diferencias:
#
#   · las columnas 1-4 vienen BIEN alineadas: `Team` es el equipo, `Position` el
#     macropuesto y `Detailed position` la posición detallada (vacía en los
#     arqueros, que se resuelven por el macropuesto);
#   · un jugador traspasado aparece en sus dos equipos, pero SICS pone todos los
#     minutos de la temporada en UNA fila y deja la otra con `Play Time` vacío y sin
#     datos — y la vacía puede ser la del equipo actual (Danny Luna: minutos en
#     Aucas, fila vacía en Delfín, donde juega hoy según Wyscout). Esas filas se
#     conservan con `sin_minutos` = True y `minutos` nulo: no se puntúan, pero dicen
#     por qué equipos pasó el jugador, que es lo que usa la tabla maestra.
#
# Vacío = 0, como en el de partido, salvo las columnas vacías en TODO el archivo
# (`Set Pieces Conceded…`, `Free Kicks Conceded`…): ahí el export no trae el
# dato, y quedan nulas para que el criterio que las use salga sin dato. Depende de
# la liga: `Goals Provoked` viene en Serie B y no en Serie A ni en Argentina. Con
# menos de MIN_FILAS jugadores no se puede distinguir "no trae el dato" de "no
# pasó", y vacío es 0.
#
# No trae liga ni temporada: salen del nombre de archivo (§8),
#     sics_temporada_<liga>_<temporada>_<lo que sea>.csv
# con guiones en lugar de espacios en la liga (LIGAPRO-SERIE-A → LIGAPRO SERIE A).
#
# Identidad: el CSV no trae el id numérico de SICS. La clave es nombre + año de
# nacimiento, "LONDONO AZARIAS ('97)". Dos filas con la misma clave en equipos
# distintos se tratan como el mismo jugador traspasado.

MIN_FILAS = 100


# ---------------------------------------------------------------------------
# Export en ESPAÑOL (descargas de 2026-10-22): mismas 142 columnas, con los
# encabezados traducidos y reordenados, y posiciones, macropuesto y pie también en
# español. Se traduce al inglés al leer (config/sics_csv_es.yaml) y el resto del
# sistema no se entera. Un encabezado en español que no esté en el diccionario
# hace fallar la lectura.

def es_espanol(enc: list[str]) -> bool:
    return bool(enc) and enc[0].strip() == 'Jugadores'


def traducir(crudo: dict) -> dict:
    """El crudo tal cual si está en inglés; si está en español, con encabezados y
    valores de posición, macropuesto y pie en inglés."""
    enc, *datos = crudo['filas']
    if not es_espanol(enc):
        return crudo
    with open(CONFIG / 'sics_csv_es.yaml', encoding='utf-8') as f:
        dic = yaml.safe_load(f)
    enc = [c.strip() for c in enc]
    faltan = [c for c in enc if c not in dic['columnas']]
    if faltan:
        raise ValueError(f"{crudo['archivo']}: encabezados en español sin traducción en sics_csv_es.yaml: {faltan}")
    nuevo = [dic['columnas'][c] for c in enc]
    valores = {nuevo.index('Position'): dic['macro'], nuevo.index('Detailed position'): dic['posicion'],
               nuevo.index('Foot'): dic['pie']}
    filas = [[valores[i].get(v.strip(), v) if i in valores else v for i, v in enumerate(fila)] for fila in datos]
    return {**crudo, 'filas': [nuevo, *filas]}


def meta_temporada(archivo: str) -> dict:
    partes = archivo.rsplit('.', 1)[0].split('_')
    if len(partes) < 4 or partes[0] != 'sics' or partes[1] != 'temporada':
        raise ValueError(f'{archivo!r}: se espera sics_temporada_<liga>_<temporada>_….csv (§8)')
    return {'liga': partes[2].replace('-', ' '), 'temporada': partes[3]}


def es_de_temporada(enc: list[str], filas: list[list[str]]) -> bool:
    """El de partido trae el macropuesto en `Team`; el de temporada, el equipo."""
    i = [c.strip() for c in enc].index('Team')
    macro = {'Goalkeeper', 'Defender', 'Midfielder', 'Forward'}
    vals = {f[i] for f in filas if len(f) > i and f[i]}
    return bool(vals) and not vals <= macro


def clave_temporada(jugador: str, anio) -> str:
    return f"{jugador} ('{int(anio) % 100:02d})" if pd.notna(anio) else jugador


def parsear_temporada(crudo: dict) -> pd.DataFrame:
    crudo = traducir(crudo)
    enc, *datos = crudo['filas']
    if not es_de_temporada(enc, datos):
        raise ValueError(f"{crudo['archivo']}: `Team` trae macropuestos; es un CSV por partido, no de temporada")
    df = pd.DataFrame(datos, columns=[c.strip() for c in enc]).rename(columns={
        'Players': 'jugador', 'Team': 'equipo', 'Position': 'macro', 'Detailed position': 'posicion',
        'Foot': 'pie', 'Citizenship': 'nacionalidad'})
    texto = TEXTO + ['equipo']
    df[texto] = df[texto].replace('', None)
    sin_minutos = (df['Play Time'].str.strip() == '').to_numpy()
    df['anio_nacimiento'] = df.nacionalidad.map(_anio).astype('Int64')
    num = [c for c in df.columns if c not in texto + ['anio_nacimiento']]
    vacias = [c for c in num if (df.loc[~sin_minutos, c].str.strip() == '').all()] \
        if (~sin_minutos).sum() >= MIN_FILAS else []
    valores = df[num].apply(lambda c: pd.to_numeric(c.replace('', None)).fillna(0))
    valores[vacias] = float('nan')
    valores.loc[sin_minutos, 'Play Time'] = float('nan')
    df = pd.concat([df[texto + ['anio_nacimiento']], valores], axis=1)
    m = meta_temporada(crudo['archivo'])
    df = df.assign(jugador_id=[clave_temporada(j, a) for j, a in zip(df.jugador, df.anio_nacimiento)],
                   liga=m['liga'], temporada=m['temporada'], archivo=crudo['archivo'], sin_minutos=sin_minutos)
    df.attrs['columnas_sin_dato'] = vacias
    return df.rename(columns={'Play Time': 'minutos'}).reset_index(drop=True)
