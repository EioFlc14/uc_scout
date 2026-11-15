"""Validación de la similaridad sin etiquetas del club: ¿se encuentra a sí mismo?

Con la fila de un jugador en un torneo se ordenan, por coseno, TODAS las filas de
otro torneo de la misma liga (mismo puesto: la matriz ya es de un puesto). Si la
representación captura al jugador y no el ruido del torneo, él mismo sale arriba.

  · top1: fracción de veces que sale primero;
  · top5: entre los cinco primeros;
  · mrr:  media de 1 / posición.

El azar da top1 ≈ 1 / (jugadores del torneo), alrededor del 1 %.
"""
import numpy as np
import pandas as pd


def coseno(E: np.ndarray) -> np.ndarray:
    return E / np.maximum(np.linalg.norm(E, axis=1, keepdims=True), 1e-9)


def rangos(E: np.ndarray, claves: pd.DataFrame) -> np.ndarray:
    """Posición del verdadero par de cada fila con pareja (1 = primero)."""
    En = coseno(np.asarray(E, dtype=float))
    c = claves.reset_index(drop=True)
    out = []
    for _, g in c.groupby('liga', sort=False):
        temps = g.temporada.unique()
        for ta in temps:
            A = g[g.temporada == ta]
            for tb in temps:
                if ta == tb:
                    continue
                B = g[g.temporada == tb]
                jb = B.jugador.values
                donde = {j: k for k, j in enumerate(jb)}
                filas = [(r, donde[j]) for r, j in enumerate(A.jugador.values) if j in donde]
                if not filas:
                    continue
                S = En[A.index.values] @ En[B.index.values].T
                for r, v in filas:
                    out.append(1 + int((S[r] > S[r, v]).sum()))
    return np.array(out, dtype=int)


def evaluar(E: np.ndarray, claves: pd.DataFrame) -> dict:
    r = rangos(E, claves)
    if len(r) == 0:
        return {'pares': 0, 'top1': np.nan, 'top5': np.nan, 'mrr': np.nan}
    return {'pares': len(r), 'top1': float((r == 1).mean()), 'top5': float((r <= 5).mean()),
            'mrr': float((1 / r).mean())}
