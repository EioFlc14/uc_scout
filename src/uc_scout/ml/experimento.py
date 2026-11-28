"""Experimentos del componente de ML del TFM, reproducibles (§5.20, §7.2 punto 25).

    uv run --group ml python -m uc_scout.ml.experimento            # completo, ~2 h
    uv run --group ml python -m uc_scout.ml.experimento --rapido   # 1 semilla, Central

Lee `data/processed/<proveedor>_indicadores.parquet` y escribe en
`analysis/ML_resultados/`:

  · `reconstruccion.csv`: autoencoder vs PCA (d = 4), los dos proveedores y
    todos los puestos. R² de reconstruir al jugador y de deducir un 20 % de
    indicadores ocultos.
  · `recuperacion.csv`: SICS, todos los puestos. ¿La fila de un jugador en un
    torneo encuentra su fila en otro torneo de la misma liga? Métodos: crudo
    (coseno sin modelo), PCA 16, autoencoder 16, métrica lineal (blanqueo de los
    pares) y red contrastiva residual.
  · `resumen.md`: las tablas, media ± desviación entre semillas.

Protocolo común: validación cruzada de 5 pliegues POR JUGADOR (nunca el mismo
jugador en entrenamiento y prueba) y 3 semillas. Wyscout: solo el export de liga
(jugadores `liga:`), un bloque de 12 meses sin pares, así que no entra en
recuperación.
"""
import argparse
import os
import time

os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '3')

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.model_selection import GroupKFold  # noqa: E402

from uc_scout import rutas  # noqa: E402
from uc_scout.ml import indicadores as IND  # noqa: E402
from uc_scout.ml import recuperacion as REC  # noqa: E402
from uc_scout.ml.metrica import blanqueo, pares  # noqa: E402

SALIDA = rutas.RAIZ / 'analysis' / 'ML_resultados'


def _leer(proveedor: str) -> pd.DataFrame:
    # con los torneos de SICS juntados en un año, los pares salen del archivo por torneo
    torneos = rutas.PROCESSED / f'{proveedor}_indicadores_torneos.parquet'
    archivo = torneos if torneos.exists() else rutas.PROCESSED / f'{proveedor}_indicadores.parquet'
    i = pd.read_parquet(archivo,
                        columns=['jugador', 'liga', 'temporada', 'puesto', 'indicador', 'sentido',
                                 'percentil', 'proveedor'])
    if proveedor == 'wyscout':
        i = i[i.jugador.str.startswith('liga:')]
    return i


def _r2(Zt, Zp, mascara):
    e = ((Zt - Zp) ** 2)[mascara].sum()
    v = ((Zt - Zt[mascara].mean()) ** 2)[mascara].sum()
    return 1 - e / v


def _pca_imputar(p, Zo, Mo, iteraciones=20):
    Zi = np.where(Mo, Zo, 0.0)
    for _ in range(iteraciones):
        Zi = np.where(Mo, Zo, p.inverse_transform(p.transform(Zi)))
    return Zi


def reconstruccion(semillas, puestos=None, d=4) -> pd.DataFrame:
    from uc_scout.ml.redes import entrenar_autoencoder
    filas = []
    for prov in ('sics', 'wyscout'):
        ind = _leer(prov)
        for puesto in sorted(puestos or ind.puesto.dropna().unique()):
            m = IND.construir(ind, puesto)
            if len(m.X) < 50:
                continue
            Z, M, grupos = m.Z, m.M, m.claves.jugador.values
            print(f'reconstrucción · {prov} · {puesto}: {len(Z)} filas, {Z.shape[1]} indicadores', flush=True)
            for s in semillas:
                rng = np.random.default_rng(s)
                acc = {k: [] for k in ('pca_rec', 'ae_rec', 'pca_imp', 'ae_imp')}
                for tr, te in GroupKFold(5, shuffle=True, random_state=s).split(Z, groups=grupos):
                    p = PCA(d, random_state=s).fit(Z[tr])
                    ae, _ = entrenar_autoencoder(Z[tr], M[tr], d, semilla=s)
                    acc['pca_rec'].append(_r2(Z[te], p.inverse_transform(p.transform(Z[te])), M[te]))
                    acc['ae_rec'].append(_r2(Z[te], ae.predict(Z[te], verbose=0), M[te]))
                    oculta = M[te] & (rng.random(M[te].shape) < 0.2)
                    Mo = M[te] & ~oculta
                    Zo = np.where(Mo, Z[te], 0.0).astype('float32')
                    acc['pca_imp'].append(_r2(Z[te], _pca_imputar(p, Zo, Mo), oculta))
                    acc['ae_imp'].append(_r2(Z[te], ae.predict(Zo, verbose=0), oculta))
                for metodo in ('pca', 'ae'):
                    filas.append({'proveedor': prov, 'puesto': puesto, 'filas': len(Z),
                                  'indicadores': Z.shape[1], 'semilla': s, 'metodo': metodo,
                                  'r2_reconstruccion': np.mean(acc[f'{metodo}_rec']),
                                  'r2_imputacion': np.mean(acc[f'{metodo}_imp'])})
    return pd.DataFrame(filas)


def recuperacion(semillas, puestos=None) -> pd.DataFrame:
    from uc_scout.ml.redes import entrenar_autoencoder, entrenar_contrastiva
    ind = _leer('sics')
    if puestos:
        ind = ind[ind.puesto.isin(puestos)]
    u = IND.construir_union(ind)
    Z, M, c = u.Z, u.M, u.claves
    print(f'recuperación · sics: {len(Z)} filas, {Z.shape[1]} indicadores, {len(u.puestos)} puestos', flush=True)
    filas = []
    for s in semillas:
        res = {}
        for k, (tr, te) in enumerate(GroupKFold(5, shuffle=True, random_state=s).split(Z, groups=c.jugador.values)):
            t0 = time.time()
            _, _, embeber = entrenar_contrastiva(u, tr, semilla=s)
            for puesto in u.puestos:
                ci = u.posiciones(puesto)
                trp = tr[c.puesto.values[tr] == puesto]
                tep = te[c.puesto.values[te] == puesto]
                Ztr, Zte = Z[np.ix_(trp, ci)], Z[np.ix_(tep, ci)]
                ct = c.iloc[tep].reset_index(drop=True)
                _, enc = entrenar_autoencoder(Ztr, M[np.ix_(trp, ci)], min(16, len(ci)), semilla=s)
                E = {'crudo': Zte,
                     'pca16': PCA(min(16, len(ci)), random_state=s).fit(Ztr).transform(Zte),
                     'autoencoder16': enc.predict(Zte, verbose=0),
                     'metrica_lineal': Zte @ blanqueo(Ztr, pares(c.iloc[trp])),
                     'contrastiva': embeber(tep)}
                for metodo, e in E.items():
                    res.setdefault((puesto, metodo), []).append(REC.evaluar(e, ct))
            print(f'  semilla {s} pliegue {k}: {time.time() - t0:.0f} s', flush=True)
        for (puesto, metodo), r in res.items():
            r = pd.DataFrame(r)
            w = r.pares.values
            filas.append({'puesto': puesto, 'semilla': s, 'metodo': metodo, 'pares': int(w.sum()),
                          **{m: float(np.average(r[m], weights=w)) for m in ('top1', 'top5', 'mrr')}})
    return pd.DataFrame(filas)


def _tabla(df, indice, metricas) -> str:
    g = df.groupby(indice + ['metodo'])[metricas]
    t = (g.mean().round(3).astype(str) + ' ± ' + g.std().fillna(0).round(3).astype(str)).unstack('metodo')
    cab = [' · '.join(indice)] + [' '.join(map(str, col)) for col in t.columns]
    filas = ['| ' + ' | '.join(cab) + ' |', '|' + '---|' * len(cab)]
    for k, fila in t.iterrows():
        k = k if isinstance(k, tuple) else (k,)
        filas.append('| ' + ' · '.join(map(str, k)) + ' | ' + ' | '.join(map(str, fila.values)) + ' |')
    return '\n'.join(filas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rapido', action='store_true', help='1 semilla y solo Central')
    ap.add_argument('--solo', choices=['reconstruccion', 'recuperacion'])
    a = ap.parse_args()
    semillas, puestos = ((0,), ['Central']) if a.rapido else ((0, 1, 2), None)
    SALIDA.mkdir(parents=True, exist_ok=True)
    sufijo = '_rapido' if a.rapido else ''
    partes = [f'# Resultados del componente de ML{" (rápido)" if a.rapido else ""}\n',
              'Generado por `uc_scout.ml.experimento`. Media ± desviación entre semillas; '
              'validación cruzada de 5 pliegues por jugador.\n']
    if a.solo in (None, 'reconstruccion'):
        r = reconstruccion(semillas, puestos)
        r.to_csv(SALIDA / f'reconstruccion{sufijo}.csv', index=False)
        partes += ['\n## Autoencoder vs PCA (d = 4), R² en jugadores no vistos\n',
                   _tabla(r, ['proveedor', 'puesto'], ['r2_reconstruccion', 'r2_imputacion'])]
    if a.solo in (None, 'recuperacion'):
        r = recuperacion(semillas, puestos)
        r.to_csv(SALIDA / f'recuperacion{sufijo}.csv', index=False)
        partes += ['\n## Recuperación del mismo jugador en otro torneo (SICS)\n',
                   _tabla(r, ['puesto'], ['top1']), '\n', _tabla(r, ['puesto'], ['mrr'])]
    (SALIDA / f'resumen{sufijo}.md').write_text('\n'.join(partes) + '\n', encoding='utf-8')
    print('listo →', SALIDA)


if __name__ == '__main__':
    main()
