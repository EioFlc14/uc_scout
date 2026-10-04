"""Matriz jugador × criterio para el ML (§5.20, opción B).

Una fila por jugador × liga × temporada evaluable, una columna por criterio que
el proveedor mide en ese puesto; el valor es el score 0-100 del criterio
(percentil en su grupo, §5.4). Es la representación común a la similaridad, al
clustering y a cualquier embedding posterior.

Criterios duplicados: si dos criterios tienen exactamente los mismos scores en
todos los jugadores —en Wyscout, `FB_001` y `FB_004` se miden con los mismos
indicadores porque sin coordenadas no se pueden separar— se deja uno y se
anota. Duplicados, pesarían doble en la distancia y fabricarían grupos.

Datos faltantes: un criterio `sin_dato` en un jugador se imputa con 50 —la
mediana de su grupo, por construcción del percentil— y se cuenta. Las filas con
más de `max_faltantes` de criterios imputados se descartan: describirían al
grupo, no al jugador.
"""
from dataclasses import dataclass

import pandas as pd

CLAVES = ['jugador', 'liga', 'temporada']


@dataclass
class Matriz:
    proveedor: str
    puesto: str
    X: pd.DataFrame            # índice (jugador, liga, temporada) × criterio_id, 0-100
    imputados: pd.DataFrame    # misma forma, True donde se imputó
    descartados: list          # filas con demasiados faltantes
    duplicados: dict           # criterio que se quitó → el idéntico que se quedó


def construir(criterios: pd.DataFrame, puesto: str, max_faltantes: float = 0.25) -> Matriz:
    c = criterios[criterios.puesto == puesto]
    proveedores = c.proveedor.unique()
    if len(proveedores) != 1:
        raise ValueError(f'Una matriz es de UN proveedor (§5.2); llegaron {list(proveedores)}')
    medibles = sorted(c[c.estado != 'no_mide'].criterio_id.unique())
    X = (c[c.criterio_id.isin(medibles)]
         .pivot_table(index=CLAVES, columns='criterio_id', values='score', dropna=False)
         .reindex(columns=medibles))
    falta = X.isna()
    malos = falta.mean(axis=1) > max_faltantes
    X, falta = X[~malos].fillna(50.0), falta[~malos]
    dup = {}
    for i, a in enumerate(X.columns):
        for b in X.columns[i + 1:]:
            if b not in dup and a not in dup and X[a].equals(X[b]):
                dup[b] = a
    X, falta = X.drop(columns=list(dup)), falta.drop(columns=list(dup))
    return Matriz(proveedores[0], puesto, X, falta, list(malos[malos].index), dup)
