"""Jugadores parecidos a uno de referencia (§5.10, §5.20 opción B).

Similaridad coseno entre perfiles de criterios centrados en 50 (el jugador
medio del grupo): dos jugadores se parecen si destacan y flaquean en lo mismo,
no por tener el mismo nivel general. Opcionalmente ponderada por el vector de
un perfil del club, para buscar parecidos "en lo que ese perfil premia".

Cada resultado explica por qué: los criterios donde los dos coinciden más lejos
de la media.

La comparación es siempre dentro de un proveedor y un puesto (§5.2). Entre
ligas distintas se compara el PERFIL relativo de cada uno a su liga, no su
nivel: un 85 en Serie B y un 85 en Uruguay no son el mismo jugador (§5.4).
"""
import numpy as np
import pandas as pd

from uc_scout.ml.matriz import Matriz


def _centrar(X: pd.DataFrame, pesos: pd.Series | None) -> pd.DataFrame:
    Z = (X - 50.0) / 50.0
    if pesos is not None:
        w = pesos.reindex(X.columns).fillna(0.0)
        Z = Z * np.sqrt(w / w.sum() * len(w))
    return Z


def parecidos(m: Matriz, referencia: tuple, n: int = 10, pesos: pd.Series | None = None,
              misma_liga: bool = False) -> pd.DataFrame:
    """`referencia` = (jugador, liga, temporada). Devuelve los n más parecidos."""
    Z = _centrar(m.X, pesos)
    if referencia not in Z.index:
        raise KeyError(f'{referencia} no está en la matriz de {m.puesto} ({m.proveedor})')
    ref = Z.loc[referencia]
    otros = Z.drop(index=referencia)
    if misma_liga:
        otros = otros[otros.index.get_level_values('liga') == referencia[1]]
    norma = np.linalg.norm(otros.values, axis=1) * np.linalg.norm(ref.values)
    sim = pd.Series(otros.values @ ref.values / np.where(norma > 0, norma, np.nan), index=otros.index)
    top = sim.sort_values(ascending=False).head(n)

    def porque(idx):
        contrib = otros.loc[idx] * ref            # mismo signo y lejos de 50 → contribuye
        return ', '.join(contrib.sort_values(ascending=False).head(3).index)

    out = top.rename('similaridad').reset_index()
    out['coinciden_en'] = [porque(i) for i in top.index]
    out['imputados'] = [int(m.imputados.loc[i].sum()) for i in top.index]
    return out
