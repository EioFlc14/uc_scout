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
