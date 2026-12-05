"""Jugadores parecidos a uno de referencia (§5.10, §5.20 opción B).

Dos métodos: `parecidos_indicadores` (por defecto, más abajo) y `parecidos`,
la línea base por criterios.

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
from sklearn.model_selection import GroupKFold

from uc_scout.ml.indicadores import MatrizIndicadores
from uc_scout.ml.matriz import Matriz
from uc_scout.ml.metrica import blanqueo, pares
from uc_scout.ml.recuperacion import coseno, evaluar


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


# ------------------------------------------------------------ por indicadores
# Método por defecto desde el 2026-11-15 (§7.2 punto 25). Con el mismo protocolo
# de recuperación (¿la fila de un jugador en un torneo encuentra la suya en otro?),
# los indicadores recuperan cerca del doble que los criterios: 5-10 criterios por
# puesto son pocos números para distinguir a un jugador. En SICS, además, la
# métrica se aprende de los pares de torneos (`metrica.blanqueo`).

MIN_PARES = 30


def metrica_para(m: MatrizIndicadores, pliegues: int = 5, semilla: int = 0) -> tuple[np.ndarray | None, dict]:
    """Métrica aprendida del puesto, SOLO si mejora la recuperación en validación cruzada.

    Con los pares "mismo jugador, otro torneo o temporada" se compara, en 5
    pliegues por jugador, el coseno crudo con el coseno en la métrica aprendida.
    Si la métrica no gana, se devuelve None y se compara en crudo. Con los datos del
    2026-12-04 gana en 4 de 7 puestos de SICS y en 3 de 8 de Wyscout, donde los pares
    son temporadas del export por jugador (§5.20). La decisión se repite con
    los datos de cada corrida, no se fija a mano.

    Devuelve (W o None, {'pares', 'top1_crudo', 'top1_metrica'}).
    """
    P = pares(m.claves)
    info = {'pares': len(P) // 2, 'top1_crudo': np.nan, 'top1_metrica': np.nan}
    if len(P) < max(MIN_PARES, 2 * m.X.shape[1]):
        return None, info
    Z, c = m.Z, m.claves
    acc = {'crudo': [], 'metrica': []}
    for tr, te in GroupKFold(pliegues, shuffle=True, random_state=semilla).split(Z, groups=c.jugador.values):
        Ptr = pares(c.iloc[tr])
        if len(Ptr) < MIN_PARES:
            continue
        ct = c.iloc[te].reset_index(drop=True)
        for k, E in (('crudo', Z[te]), ('metrica', Z[te] @ blanqueo(Z[tr], Ptr))):
            e = evaluar(E, ct)
            if e['pares']:
                acc[k].append((e['top1'], e['pares']))
    if not acc['crudo']:
        return None, info
    for k, v in acc.items():
        info[f'top1_{k}'] = float(np.average([a for a, _ in v], weights=[n for _, n in v]))
    if info['top1_metrica'] <= info['top1_crudo']:
        return None, info
    return blanqueo(Z, P), info


def parecidos_indicadores(m: MatrizIndicadores, referencia: tuple, n: int = 10,
                          W: np.ndarray | None = None, misma_liga: bool = False,
                          excluir_mismo_jugador: bool = True) -> pd.DataFrame:
    """Los n más parecidos a `referencia` = (jugador, liga, temporada).

    Coseno sobre los indicadores (percentil centrado en 50), en el espacio de la
    métrica `W` si la hay. `coinciden_en`: los indicadores donde los dos se apartan
    de la mediana en la misma dirección, en la escala original para que se lea.
    Por defecto no devuelve al propio jugador en otro torneo: ya se sabe que se
    parece a sí mismo.
    """
    if referencia not in m.X.index:
        raise KeyError(f'{referencia} no está en la matriz de {m.puesto} ({m.proveedor})')
    Z = pd.DataFrame(m.Z, index=m.X.index, columns=m.X.columns)
    E = Z.values @ W if W is not None else Z.values
    pos = m.X.index.get_loc(referencia)
    sim = coseno(E) @ coseno(E[[pos]])[0]
    s = pd.Series(sim, index=m.X.index).drop(index=referencia)
    if excluir_mismo_jugador:
        s = s[s.index.get_level_values('jugador') != referencia[0]]
    if misma_liga:
        s = s[s.index.get_level_values('liga') == referencia[1]]
    top = s.sort_values(ascending=False).head(n)
    ref = Z.loc[referencia]
    faltan = m.X.isna().sum(axis=1)

    def porque(i):
        return ', '.join((Z.loc[i] * ref).sort_values(ascending=False).head(3).index)

    out = top.rename('similaridad').reset_index()
    out['coinciden_en'] = [porque(i) for i in top.index]
    out['sin_dato'] = [int(faltan.loc[i]) for i in top.index]
    return out
