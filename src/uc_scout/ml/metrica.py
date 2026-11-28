"""Métrica de similaridad aprendida de los pares "mismo jugador, otro torneo".

La señal autosupervisada del TFM (§5.20): SICS entrega un CSV por torneo
(Apertura, Clausura, Intermedio; §6, no se juntan), así que el mismo jugador
aparece varias veces en la misma liga. Dos filas del mismo jugador son un par
positivo: lo que cambia entre ellas es ruido de torneo; lo que se mantiene es el
jugador. No hace falta que el club etiquete nada.

`blanqueo`: aprendizaje de métrica LINEAL. Se estima la covarianza de las
diferencias dentro de cada par y se blanquea con ella: los indicadores (y las
combinaciones de indicadores) que varían mucho de un torneo a otro del mismo
jugador pesan menos. Es el método que se adopta para "Parecidos" en SICS: en la
validación cruzada empata con la red contrastiva y es mucho más simple (§7.2
punto 25).

Wyscout no tiene pares: su export de liga es un solo bloque de 12 meses (§2).
Ahí no se aprende métrica y se compara con el coseno sobre los indicadores.
"""
import numpy as np
import pandas as pd


def pares(claves: pd.DataFrame) -> np.ndarray:
    """Posiciones (a, b) de filas del mismo jugador y liga en temporadas distintas.

    `claves`: columnas jugador, liga, temporada (y opcionalmente puesto), en el
    orden de las filas de la matriz. Devuelve los dos sentidos de cada par.
    """
    por = ['jugador', 'liga'] + (['puesto'] if 'puesto' in claves else [])
    c = claves.reset_index(drop=True)
    out = []
    for _, g in c.groupby(por, sort=False):
        if len(g) < 2:
            continue
        p, t = g.index.values, g.temporada.values
        out += [(p[i], p[j]) for i in range(len(p)) for j in range(len(p)) if i != j and t[i] != t[j]]
    return np.array(out, dtype=int).reshape(-1, 2)


def blanqueo(Z: np.ndarray, P: np.ndarray, ridge: float = 1e-3) -> np.ndarray:
    """Matriz W (n × n) con covarianza de las diferencias de los pares = identidad.

    `ridge` regulariza las direcciones donde los pares casi no varían, que si no
    recibirían un peso enorme.
    """
    if len(P) < 2:
        raise ValueError('Hacen falta pares (mismo jugador en dos torneos) para aprender la métrica')
    D = Z[P[:, 0]] - Z[P[:, 1]]
    C = np.cov(D, rowvar=False) + ridge * np.eye(Z.shape[1])
    w, V = np.linalg.eigh(C)
    W = V @ np.diag(w ** -0.5) @ V.T
    return W / np.linalg.norm(W, 2)            # escala estable; el coseno no cambia
