"""Matriz jugador × indicador para los modelos del TFM (§5.20).

A diferencia de `matriz.py` (jugador × criterio, 5-10 columnas por puesto), aquí
cada columna es un indicador: el percentil 0-100 en su grupo (liga × temporada ×
puesto, §5.4). Son 10-38 columnas por puesto, que es lo que necesita cualquier
modelo que comprima o aprenda una métrica (experimentos de noviembre de 2026,
§7.2 punto 25): con 5-10 criterios no hay nada que comprimir.

Reglas:
  · un proveedor y un puesto por matriz (§5.2, §5.19);
  · fuera los indicadores `sentido: sin_definir` (no puntúan, §7.2 punto 14) y
    los que faltan en más de la mitad del puesto (hueco de la fuente, no del
    jugador);
  · un indicador que aparece en varios criterios cuenta una vez;
  · fuera las filas con más de `max_faltantes` indicadores sin dato;
  · los huecos que quedan se guardan en la máscara `M`. `Z` los llena con 0 (=
    percentil 50, la mediana del grupo) solo para poder multiplicar matrices: los
    modelos que aprenden usan la máscara, y nada de esto vuelve al score de un
    criterio (§5.18).
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

CLAVES = ['jugador', 'liga', 'temporada']


@dataclass
class MatrizIndicadores:
    proveedor: str
    puesto: str
    X: pd.DataFrame          # índice (jugador, liga, temporada) × indicador, percentil 0-100, con NaN
    descartados: int         # filas con demasiados faltantes

    @property
    def M(self) -> np.ndarray:
        """True donde hay dato."""
        return self.X.notna().values

    @property
    def Z(self) -> np.ndarray:
        """Centrado en la mediana del grupo y en [-1, 1]; los huecos valen 0."""
        return ((self.X.fillna(50.0).values - 50.0) / 50.0).astype('float32')

    @property
    def claves(self) -> pd.DataFrame:
        return self.X.index.to_frame(index=False)


def construir(indicadores: pd.DataFrame, puesto: str, max_faltantes: float = 0.25,
              min_presencia: float = 0.5, ligas: list[str] | None = None,
              temporadas: list[str] | None = None) -> MatrizIndicadores:
    i = indicadores[indicadores.puesto == puesto]
    if ligas is not None:
        i = i[i.liga.isin(ligas)]
    if temporadas is not None:
        i = i[i.temporada.isin(temporadas)]
    proveedores = i.proveedor.unique()
    if len(proveedores) != 1:
        raise ValueError(f'Una matriz es de UN proveedor (§5.2); llegaron {list(proveedores)}')
    i = i[i.sentido != 'sin_definir'].drop_duplicates(CLAVES + ['indicador'])
    X = i.pivot_table(index=CLAVES, columns='indicador', values='percentil')
    X = X.loc[:, X.notna().mean() > min_presencia]
    malos = X.isna().mean(axis=1) > max_faltantes
    X = X[~malos].sort_index()
    return MatrizIndicadores(proveedores[0], puesto, X, int(malos.sum()))


@dataclass
class MatrizUnion:
    """Todos los puestos de un proveedor en una sola matriz, para entrenar una red
    con más pares. Las columnas son la unión de los indicadores de cada puesto; un
    indicador que el puesto no usa vale NaN (y 0 en `Z`), y el puesto va como
    entrada aparte. La comparación sigue siendo dentro del puesto (§5.19)."""
    proveedor: str
    X: pd.DataFrame                    # índice (jugador, liga, temporada, puesto) × indicador
    columnas: dict[str, list[str]]     # puesto → sus indicadores
    puestos: list[str]

    @property
    def M(self) -> np.ndarray:
        return self.X.notna().values

    @property
    def Z(self) -> np.ndarray:
        return ((self.X.fillna(50.0).values - 50.0) / 50.0).astype('float32')

    @property
    def claves(self) -> pd.DataFrame:
        return self.X.index.to_frame(index=False)

    @property
    def puesto_id(self) -> np.ndarray:
        return self.claves.puesto.map(self.puestos.index).values.astype('int32')

    def posiciones(self, puesto: str) -> list[int]:
        return [self.X.columns.get_loc(c) for c in self.columnas[puesto]]


def construir_union(indicadores: pd.DataFrame, **kw) -> MatrizUnion:
    bloques, columnas = [], {}
    for puesto in sorted(indicadores.puesto.dropna().unique()):
        m = construir(indicadores, puesto, **kw)
        if m.X.empty:
            continue
        columnas[puesto] = list(m.X.columns)
        X = m.X.copy()
        X.index = pd.MultiIndex.from_frame(m.claves.assign(puesto=puesto))
        bloques.append(X)
    X = pd.concat(bloques)
    X = X[sorted(X.columns)]
    return MatrizUnion(indicadores.proveedor.iloc[0], X, columnas, list(columnas))
