"""Shrinkage y percentil. Sin datos reales suficientes (un partido), se prueban
contra casos de valor conocido y contra simulaciones con la verdad conocida."""
import numpy as np
import pandas as pd
import pytest

from uc_scout.scoring.estadistica import (Prior, encoger_proporcion, encoger_tasa, percentil,
                                          prior_proporcion, prior_tasa)


def test_ejemplo_del_documento():
    # 10 goles en 100 tiros virtuales: A 5/6 → 15/106; B 20/100 → 30/200
    pr = Prior(media=0.10, fuerza=100, tau2=0)
    a, b = encoger_proporcion([5, 20], [6, 100], pr)
    assert a == pytest.approx(15 / 106)
    assert b == pytest.approx(0.15)
    assert b > a


def test_beta_binomial_recupera_el_prior():
    rng = np.random.default_rng(0)
    p = rng.beta(20, 80, 2000)                 # media 0,20 · fuerza real 100
    n = rng.integers(20, 500, 2000)
    x = rng.binomial(n, p)
    pr = prior_proporcion(x, n)
    assert pr.media == pytest.approx(0.20, abs=0.01)
    assert 70 < pr.fuerza < 140
    # encoger mejora el error frente a la tasa cruda
    crudo, enc = x / n, encoger_proporcion(x, n, pr)
    assert ((enc - p) ** 2).mean() < ((crudo - p) ** 2).mean()


def test_gamma_poisson_recupera_el_prior():
    rng = np.random.default_rng(1)
    lam = rng.gamma(8, 1 / 2, 2000)            # media 4 por 90 · varianza 2 → B = 2
    e = rng.uniform(1, 30, 2000)               # partidos completos jugados
    y = rng.poisson(lam * e)
    pr = prior_tasa(y, e)
    assert pr.media == pytest.approx(4, rel=0.03)
    assert 1.5 < pr.fuerza < 2.7
    crudo, enc = y / e, encoger_tasa(y, e, pr)
    assert ((enc - lam) ** 2).mean() < ((crudo - lam) ** 2).mean()


def test_sin_variacion_real_todos_a_la_media():
    # todos con la misma tasa real: el prior pesa lo máximo y encoge fuerte
    rng = np.random.default_rng(2)
    n = rng.integers(50, 200, 300)
    x = rng.binomial(n, 0.3)
    pr = prior_proporcion(x, n)
    assert pr.fuerza >= 1000
    assert np.ptp(encoger_proporcion(x, n, pr)) < np.ptp(x / n) / 2


def test_percentil():
    s = pd.Series([1, 2, 3, 4])
    assert percentil(s).tolist() == [12.5, 37.5, 62.5, 87.5]
    assert percentil(s, menos_es_mejor=True).tolist() == [87.5, 62.5, 37.5, 12.5]
    assert percentil(pd.Series([7.0])).tolist() == [50.0]
    assert percentil(pd.Series([1, 1, 3])).tolist() == pytest.approx([100 / 3, 100 / 3, 250 / 3])
    g = pd.Series(['a', 'a', 'b', 'b'])
    assert percentil(pd.Series([1, 2, 100, 200]), g).tolist() == [25, 75, 25, 75]
