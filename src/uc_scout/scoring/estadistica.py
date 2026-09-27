"""Shrinkage por bayes empírico y percentil dentro del grupo (§5.12, §5.21).

Cadena: suma de temporada → shrinkage → percentil en el grupo → media del
criterio → peso del perfil. Este módulo hace los dos pasos del medio.

Porcentajes (éxitos / intentos) → Beta-Binomial:
    a cada jugador se le suman M intentos "virtuales" con la tasa media μ de su
    grupo: p̃ = (x + μ·M) / (n + M). M (fuerza del prior) se estima del grupo.

Conteos por 90 (eventos / exposición en unidades de 90') → Gamma-Poisson:
    λ̃ = (y + μ·B) / (e + B), con B "partidos virtuales" estimados del grupo.

En los dos casos, M y B salen de cuánto varían los jugadores de verdad una vez
descontado el ruido de muestreo (estimador de momentos). Si el grupo no muestra
variación real, el prior no puede pesar más que todo el volumen del grupo junto:
ese es el tope.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Prior:
    media: float        # μ: tasa media del grupo
    fuerza: float       # M o B: intentos / exposición virtual
    tau2: float         # varianza real entre jugadores estimada (0 = no detectada)


def _varianza_entre(tasa, peso, media, ruido_unitario) -> float:
    """Varianza entre jugadores descontando el ruido de muestreo (momentos, con
    pesos = volumen de cada jugador)."""
    k, W = len(peso), peso.sum()
    if k < 2:
        return 0.0
    q = (peso * (tasa - media) ** 2).sum()
    return max((q - (k - 1) * ruido_unitario) / (W - (peso ** 2).sum() / W), 0.0)


def prior_proporcion(exitos, intentos) -> Prior:
    x, n = np.asarray(exitos, float), np.asarray(intentos, float)
    x, n = x[n > 0], n[n > 0]
    mu = x.sum() / n.sum()
    tau2 = _varianza_entre(x / n, n, mu, mu * (1 - mu))
    tope = n.sum()
    fuerza = tope if tau2 == 0 else min(mu * (1 - mu) / tau2 - 1, tope)
    return Prior(mu, max(fuerza, 0.0), tau2)


def encoger_proporcion(exitos, intentos, prior: Prior):
    return (np.asarray(exitos, float) + prior.media * prior.fuerza) / \
           (np.asarray(intentos, float) + prior.fuerza)


def prior_tasa(eventos, exposicion) -> Prior:
    y, e = np.asarray(eventos, float), np.asarray(exposicion, float)
    y, e = y[e > 0], e[e > 0]
    mu = y.sum() / e.sum()
    tau2 = _varianza_entre(y / e, e, mu, mu)
    tope = e.sum()
    fuerza = tope if tau2 == 0 else min(mu / tau2, tope)
    return Prior(mu, fuerza, tau2)


def encoger_tasa(eventos, exposicion, prior: Prior):
    return (np.asarray(eventos, float) + prior.media * prior.fuerza) / \
           (np.asarray(exposicion, float) + prior.fuerza)


def percentil(valores: pd.Series, grupos=None, menos_es_mejor: bool = False) -> pd.Series:
    """Percentil 0-100 dentro de cada grupo, con rango medio para los empates:
    (rango_medio − 0,5) / n · 100. El jugador mediano da 50; uno solo en su grupo, 50.
    Con `menos_es_mejor` se invierte (pérdidas, regates sufridos…)."""
    g = valores.groupby(grupos) if grupos is not None else valores.groupby(lambda _: 0)
    r = g.rank(method='average')
    n = g.transform('count')
    p = (r - 0.5) / n * 100
    return 100 - p if menos_es_mejor else p
