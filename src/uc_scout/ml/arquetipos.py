"""Arquetipos emergentes por puesto (§5.10, §5.20 opción B). Línea base.

Arquetipo ≠ perfil del club. El perfil es un vector de pesos que el club
escribió (qué se premia); el arquetipo es un grupo que sale de los datos (qué
hay). Nadie etiqueta jugadores: el arquetipo se describe por sus criterios
marcados, no por un nombre impuesto.

Método: scores centrados → se quita el NIVEL de cada jugador (su propia media) →
PCA (varianza explicada ≥ `var_pca`) → k-means con k elegido por silueta en
[k_min, k_max].

Por qué se quita el nivel: sin hacerlo, el clustering separa "buenos" de
"flojos" —en una liga sintética de prueba, los mejores de los tres perfiles de central caían todos en
el mismo grupo—. Eso ya lo dice el ranking. Un arquetipo es una FORMA: en qué
destaca un jugador respecto de sí mismo. El nivel medio de cada arquetipo se
informa aparte (`describir`).

Un clustering forzado sobre ruido inventa arquetipos. Se declaran fiables solo
si cumplen las tres:
  · separan (silueta ≥ SILUETA_MINIMA);
  · separan MÁS que una referencia nula: nubes gaussianas con la misma
    covarianza, que tienen los mismos ejes dominantes pero ningún grupo. Sin
    esto, k-means corta un eje continuo en dos —"despeja mucho / despeja poco"—
    con buena silueta y estable, y eso no es un arquetipo (visto en una liga sintética,
    2026-10-04: Despejes está en cuatro criterios del central de Wyscout);
  · son estables al remuestrear (ARI ≥ ARI_MINIMO).

Validación (`validar`), la misma que tendrá que pasar el autoencoder:
  · silueta: separación de los grupos;
  · estabilidad: ARI medio entre el clustering completo y el de remuestreos;
  · cruce con perfiles (§5.10): pureza de arquetipo entre los mejores de cada
    perfil. Si los pesos del club describen algo real, sus mejores deberían
    concentrarse en pocos arquetipos.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score

from uc_scout.ml.matriz import Matriz

SILUETA_MINIMA = 0.25      # separación mínima para hablar de grupos
ARI_MINIMO = 0.75          # estabilidad mínima al remuestrear el 80 % de los jugadores


@dataclass
class Arquetipos:
    puesto: str
    proveedor: str
    k: int
    etiquetas: pd.Series                 # índice de la matriz → arquetipo
    centroides: pd.DataFrame             # arquetipo × criterio, en escala 0-100
    silueta: float
    siluetas_por_k: dict = field(default_factory=dict)
    componentes: int = 0

    @property
    def con_estructura(self) -> bool:
        return self.silueta >= SILUETA_MINIMA

    def describir(self, nombres: dict[str, str] | None = None, n: int = 3) -> pd.DataFrame:
        """Cada arquetipo por sus criterios más marcados, por encima y por debajo de 50."""
        filas = []
        for a, c in self.centroides.iterrows():
            d = (c - c.mean()).sort_values()          # forma: respecto de su propio nivel
            nom = (lambda x: nombres.get(x, x)) if nombres else (lambda x: x)
            filas.append({'arquetipo': a, 'jugadores': int((self.etiquetas == a).sum()),
                          'nivel_medio': round(float(c.mean()), 1),
                          'destaca_en': ', '.join(f'{nom(x)} ({c[x]:.0f})' for x in d.index[::-1][:n] if d[x] > 0),
                          'flojo_en': ', '.join(f'{nom(x)} ({c[x]:.0f})' for x in d.index[:n] if d[x] < 0)})
        return pd.DataFrame(filas)


def _embeber(X: pd.DataFrame, var_pca: float, semilla: int):
    Z = (X.values - 50.0) / 50.0
    Z = Z - Z.mean(axis=1, keepdims=True)            # fuera el nivel: queda la forma
    pca = PCA(n_components=var_pca, svd_solver='full', random_state=semilla).fit(Z)
    return pca.transform(Z), pca.n_components_


def ajustar(m: Matriz, k_min: int = 2, k_max: int = 6, var_pca: float = 0.9,
            semilla: int = 0) -> Arquetipos:
    if len(m.X) < 3 * k_min:
        raise ValueError(f'{m.puesto}: {len(m.X)} jugadores no alcanzan para agrupar')
    E, ncomp = _embeber(m.X, var_pca, semilla)
    siluetas, modelos = {}, {}
    for k in range(k_min, min(k_max, len(m.X) - 1) + 1):
        km = KMeans(n_clusters=k, n_init=10, random_state=semilla).fit(E)
        siluetas[k], modelos[k] = float(silhouette_score(E, km.labels_)), km
    k = max(siluetas, key=siluetas.get)
    etq = pd.Series(modelos[k].labels_, index=m.X.index, name='arquetipo')
    cent = m.X.groupby(etq.values).mean()
    return Arquetipos(m.puesto, m.proveedor, k, etq, cent, siluetas[k], siluetas, ncomp)


def estabilidad(m: Matriz, a: Arquetipos, remuestreos: int = 20, frac: float = 0.8,
                var_pca: float = 0.9, semilla: int = 0) -> float:
    """ARI medio entre el clustering completo y el de submuestras (mismo k)."""
    rng = np.random.default_rng(semilla)
    aris = []
    for _ in range(remuestreos):
        idx = rng.choice(len(m.X), int(frac * len(m.X)), replace=False)
        sub = m.X.iloc[idx]
        E, _ = _embeber(sub, var_pca, semilla)
        lab = KMeans(n_clusters=a.k, n_init=10, random_state=semilla).fit_predict(E)
        aris.append(adjusted_rand_score(a.etiquetas.iloc[idx].values, lab))
    return float(np.mean(aris))


def cruce_perfiles(a: Arquetipos, perfiles: pd.DataFrame, top: float = 0.2) -> pd.DataFrame:
    """Para cada perfil del puesto: en qué arquetipos caen sus mejores (top 20 %).

    `perfiles`: la salida del motor (jugador, liga, temporada, perfil, puntos).
    pureza = cuota del arquetipo más frecuente entre esos mejores; la referencia
    es la cuota de ese arquetipo en todo el puesto.
    """
    p = perfiles[perfiles.puesto == a.puesto].set_index(['jugador', 'liga', 'temporada'])
    filas = []
    for perfil, g in p.groupby('perfil'):
        g = g[g.index.isin(a.etiquetas.index)]
        mejores = g.puntos.nlargest(max(1, int(top * len(g)))).index
        cuotas = a.etiquetas.loc[mejores].value_counts(normalize=True)
        dom = cuotas.index[0]
        filas.append({'perfil': perfil, 'mejores': len(mejores), 'arquetipo_dominante': dom,
                      'pureza': float(cuotas.iloc[0]),
                      'referencia': float((a.etiquetas == dom).mean())})
    return pd.DataFrame(filas)


def silueta_nula(m: Matriz, a: Arquetipos, n: int = 20, var_pca: float = 0.9,
                 semilla: int = 0, cuantil: float = 0.95) -> float:
    """Cuantil de la silueta con el mismo k sobre gaussianas de igual covarianza."""
    E, _ = _embeber(m.X, var_pca, semilla)
    rng = np.random.default_rng(semilla)
    cov, media = np.cov(E, rowvar=False), E.mean(axis=0)
    sil = []
    for _ in range(n):
        G = rng.multivariate_normal(media, np.atleast_2d(cov), len(E))
        lab = KMeans(n_clusters=a.k, n_init=10, random_state=semilla).fit_predict(G)
        sil.append(silhouette_score(G, lab))
    return float(np.quantile(sil, cuantil))


def validar(m: Matriz, a: Arquetipos, perfiles: pd.DataFrame | None = None) -> dict:
    ari = estabilidad(m, a)
    nula = silueta_nula(m, a)
    out = {'puesto': a.puesto, 'proveedor': a.proveedor, 'jugadores': len(m.X), 'k': a.k,
           'componentes_pca': a.componentes, 'silueta': round(a.silueta, 3),
           'silueta_nula_p95': round(nula, 3), 'estabilidad_ari': round(ari, 3),
           'fiable': bool(a.con_estructura and a.silueta > nula and ari >= ARI_MINIMO)}
    if perfiles is not None:
        out['cruce_perfiles'] = cruce_perfiles(a, perfiles).to_dict('records')
    return out
