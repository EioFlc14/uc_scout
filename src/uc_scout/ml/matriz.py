"""Matriz jugador × criterio para el ML (§5.20, opción B).

Una fila por jugador × liga × temporada evaluable, una columna por criterio que
el proveedor mide en ese puesto; el valor es el score 0-100 del criterio
(percentil en su grupo, §5.4). Es la representación común a la similaridad, al
clustering y a cualquier embedding posterior.

Criterios duplicados: si dos criterios tienen exactamente los mismos scores en
todos los jugadores —en Wyscout, `FB_001` y `FB_004` se miden con los mismos
indicadores porque sin coordenadas no se pueden separar— se deja uno y se
anota. Duplicados, pesarían doble en la distancia y fabricarían grupos.

Criterios sin dato en todo el puesto: se quitan y se anotan en `sin_dato`. No
describen a ningún jugador, son un hueco de la fuente — pasa con los criterios de
métricas derivadas en una liga con CSV de temporada y sin JSON (§7.2 punto 21).
Imputados, dejarían a todos los jugadores por encima de `max_faltantes`.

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
    sin_dato: list = None      # criterios medibles sin dato en ningún jugador del puesto


def construir(criterios: pd.DataFrame, puesto: str, max_faltantes: float = 0.25) -> Matriz:
    c = criterios[criterios.puesto == puesto]
    proveedores = c.proveedor.unique()
    if len(proveedores) != 1:
        raise ValueError(f'Una matriz es de UN proveedor (§5.2); llegaron {list(proveedores)}')
    medibles = sorted(c[c.estado != 'no_mide'].criterio_id.unique())
    X = (c[c.criterio_id.isin(medibles)]
         .pivot_table(index=CLAVES, columns='criterio_id', values='score', dropna=False)
         .reindex(columns=medibles))
    sin_dato = [c for c in X.columns if X[c].isna().all()]
    X = X.drop(columns=sin_dato)
    falta = X.isna()
    malos = falta.mean(axis=1) > max_faltantes
    X, falta = X[~malos].fillna(50.0), falta[~malos]
    dup = {}
    for i, a in enumerate(X.columns):
        for b in X.columns[i + 1:]:
            if b not in dup and a not in dup and X[a].equals(X[b]):
                dup[b] = a
    X, falta = X.drop(columns=list(dup)), falta.drop(columns=list(dup))
    return Matriz(proveedores[0], puesto, X, falta, list(malos[malos].index), dup, sin_dato)
