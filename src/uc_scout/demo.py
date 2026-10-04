"""Liga SINTÉTICA para desarrollar y enseñar el dashboard mientras no hay partidos.

Con un solo partido real, cada grupo de comparación tiene 1-3 jugadores y un
percentil no dice nada. Esto fabrica una liga entera —10 equipos, 30 jornadas—
con las mismas columnas que usan los indicadores, y la pasa por el MISMO motor
que los datos reales. Nada de lo que sale de aquí describe a un jugador real:
los nombres son "DEMO", la liga se llama "DEMO · sintético" y el manifiesto
lleva `sintetico: true`, que el dashboard muestra en cada página.

Cómo se fabrica cada columna, por proveedor:
  · nivel de referencia = media por 90 en la muestra real (el partido de SICS,
    los 188 partidos de Wyscout); si en la muestra es 0, un nivel bajo fijo;
  · cada jugador tiene un multiplicador propio por columna (log-normal), y cada
    partido es un conteo de Poisson;
  · las columnas que son numerador de un % se fabrican como Binomial de su
    denominador, así nunca lo superan; la tasa de cada jugador sale de una Beta
    centrada en la tasa real de la muestra;
  · métricas de modelo (xG…) con Gamma; goles evitados, con Normal centrada en 0;
  · segundos de retención = recepciones × un tempo propio de 2-4,5 s.
No reproduce correlaciones entre columnas ni diferencias reales entre puestos.

Uso:  uv run python -m uc_scout.demo [--salida DIR]
"""
import argparse
import datetime
import json
from pathlib import Path

import numpy as np
import pandas as pd

from uc_scout.ingest import obtener
from uc_scout.ingest.sics_csv import parsear as parsear_csv
from uc_scout.ingest.sics_json import parsear as parsear_json
from uc_scout.ingest.wyscout_xlsx import parsear as parsear_wy
from uc_scout.metrics.tabla_sics import tabla_partido
from uc_scout.pipeline import escribir, guardar_maestra
from uc_scout.rutas import DATA, PROCESSED
from uc_scout.scoring.motor import _yaml, columnas_usadas, puntuar, temporada, version_config

LIGA = 'DEMO · sintético'
TEMPORADA = '2026'
PLANTILLA = {'Arquero': 2, 'Central': 4, 'Lateral': 4, 'Mediocentro': 2, '2 altura': 3,
             '3 altura': 2, 'Extremo': 4, 'Delantero': 3}
EQUIPOS, JORNADAS = 10, 30
NIVEL_MINIMO = 0.3          # por 90, para columnas que en la muestra valen 0
SIN_SHRINK_NEG = {'GK Goals Prevented'}


def restricciones(cfg: dict) -> dict[str, set[str]]:
    """columna → denominadores que no puede superar (de los indicadores %)."""
    r: dict[str, set[str]] = {}
    for c in cfg['criterios'].values():
        for i in c['indicadores']:
            if i['tipo'] == 'proporcion':
                r.setdefault(i['num'], set()).add(i['den'])
    return r


def referencia(muestra: pd.DataFrame, cols: set[str]) -> tuple[dict, dict]:
    """Nivel por 90 de cada columna y tasa de cada par num/den en la muestra real."""
    m = muestra[muestra.minutos > 0]
    e90 = m.minutos.sum() / 90
    nivel = {}
    for c in cols:
        v = pd.to_numeric(m[c], errors='coerce') if c in m else pd.Series(dtype=float)
        nivel[c] = float(v.sum() / e90) if v.notna().any() and v.sum() > 0 else NIVEL_MINIMO
    return nivel, {}


def plantilla(rng) -> pd.DataFrame:
    filas, n = [], 0
    for e in range(1, EQUIPOS + 1):
        for puesto, k in PLANTILLA.items():
            for _ in range(k):
                n += 1
                filas.append({'jugador_id': f'DEMO{n:03d}', 'nombre': f'Jugador DEMO {n:03d}',
                              'equipo': f'Equipo DEMO {e:02d}', 'puesto': puesto,
                              'anio_nacimiento': int(rng.integers(1992, 2007)),
                              'pie': rng.choice(['derecho', 'izquierdo', 'ambos'], p=[.7, .25, .05])})
    return pd.DataFrame(filas)


def partidos(jug: pd.DataFrame, rng) -> pd.DataFrame:
    """Jugador × jornada con minutos: titulares habituales y suplentes."""
    filas = []
    for j in jug.itertuples():
        regular = rng.random() < 0.6
        for jor in range(1, JORNADAS + 1):
            if rng.random() < (0.85 if regular else 0.4):
                minutos = float(rng.choice([90, 90, 90, 75, 60, 45, 20]) if regular else rng.choice([90, 60, 30, 15]))
                filas.append({'jugador': j.jugador_id, 'liga': LIGA, 'temporada': TEMPORADA,
                              'puesto': j.puesto, 'minutos': minutos, 'jornada': jor,
                              'fecha': pd.Timestamp('2026-02-01') + pd.Timedelta(weeks=jor - 1)})
    return pd.DataFrame(filas)


def fabricar(base: pd.DataFrame, cols: set[str], nivel: dict, tasas_reales: dict,
             restr: dict, modelo: set[str], rng) -> pd.DataFrame:
    d = base
    nuevas: dict[str, np.ndarray] = {}
    jugadores = d.jugador.unique()
    e90 = d.minutos.to_numpy() / 90
    idx = pd.Index(jugadores).get_indexer(d.jugador)
    hechas: set[str] = set()
    pendientes = set(cols)
    while pendientes:
        listas = {c for c in pendientes if restr.get(c, set()) <= hechas | (restr.get(c, set()) - cols)}
        if not listas:
            raise ValueError(f'dependencias circulares: {pendientes}')
        for c in sorted(listas):
            mult = rng.lognormal(0, 0.45, len(jugadores))[idx]
            dens = [x for x in restr.get(c, set()) if x in cols]
            if c == 'Retention Seconds':
                tempo = rng.uniform(2, 4.5, len(jugadores))[idx]
                nuevas[c] = np.round(nuevas['Receptions followed by Pass'] * tempo)
            elif c in SIN_SHRINK_NEG:
                nuevas[c] = rng.normal(0, 0.35, len(d))
            elif c in modelo:
                nuevas[c] = rng.gamma(2, nivel[c] * mult * e90 / 2)
            elif dens:
                tope = np.minimum.reduce([nuevas[x] for x in dens]).astype(int)
                ref = tasas_reales.get(c, 0.5)
                p = rng.beta(ref * 20 + 1, (1 - ref) * 20 + 1, len(jugadores))[idx]
                nuevas[c] = rng.binomial(tope, p)
            else:
                nuevas[c] = rng.poisson(nivel[c] * mult * e90)
            hechas.add(c)
        pendientes -= listas
    return pd.concat([d, pd.DataFrame(nuevas, index=d.index)], axis=1)


def tasas(muestra: pd.DataFrame, restr: dict) -> dict:
    t = {}
    for num, dens in restr.items():
        den = sorted(dens)[0]
        if num in muestra and den in muestra:
            n, m = pd.to_numeric(muestra[num], errors='coerce').sum(), pd.to_numeric(muestra[den], errors='coerce').sum()
            if m > 0:
                t[num] = float(min(max(n / m, 0.05), 0.95))
    return t


def muestra_sics(cols):
    p = parsear_json(obtener('sics', str(DATA / 'LIBERTAD FC - UNIVERSIDAD CATOLICA.json')))
    c = parsear_csv(obtener('sics_csv', str(DATA / 'SICS.tv-players J24.csv')))
    return tabla_partido(p, c, cols)


def muestra_wyscout():
    return parsear_wy(obtener('wyscout', str(DATA / 'Player stats A. Londoño - Wyscout.xlsx')))


def ejecutar(salida: Path = PROCESSED, semilla: int = 7) -> dict:
    rng = np.random.default_rng(semilla)
    jug = plantilla(rng)
    base = partidos(jug, rng)
    info = {}
    for prov, muestra in (('sics', None), ('wyscout', None)):
        cfg = _yaml(f'indicadores_{prov}.yaml')
        cols = columnas_usadas(cfg)
        muestra = muestra_sics(cols) if prov == 'sics' else muestra_wyscout()
        restr = restricciones(cfg)
        # la retención depende de las recepciones: se fabrica después
        if 'Retention Seconds' in cols:
            restr.setdefault('Retention Seconds', set()).add('Receptions followed by Pass')
        nivel, _ = referencia(muestra, cols)
        d = fabricar(base, cols, nivel, tasas(muestra, restr), restr, set(cfg.get('metricas_modelo') or []), rng)
        t = temporada(d, 'jugador', 'liga', 'temporada', cols)
        r = puntuar(t, prov)
        from uc_scout.pipeline import por_partido
        pp = por_partido(d, 'jugador', 'liga', 'Jornada ' + d.jornada.astype(str), cols)
        escribir(salida, prov, r, jug.drop(columns='puesto'), t, pp)
        info[prov] = {'jugadores': int(jug.shape[0]), 'evaluables': int(r.criterios.jugador.nunique())}
    # mercado sintético, para ver los filtros de costo (nunca un valor real)
    n = len(jug)
    mer = pd.DataFrame({'jugador': jug.jugador_id, 'metodo': 'demo', 'tm_id': range(1, n + 1),
                        'valor_eur': np.round(rng.lognormal(12.5, 1.0, n), -4),
                        'contrato_hasta': rng.choice(['2026-12-31', '2027-12-31', '2028-06-30'], n),
                        'cedido_por': None, 'agente': None, 'club': jug.equipo,
                        'fecha_nacimiento': jug.anio_nacimiento.astype(str) + '-06-15', 'pie': jug.pie})
    pd.concat([mer.assign(proveedor=p) for p in ('sics', 'wyscout')]).to_parquet(salida / 'mercado.parquet', index=False)
    # en la demo, el mismo id en los dos proveedores: enlace trivial
    guardar_maestra(salida, pd.DataFrame({'jugador_wyscout': jug.jugador_id, 'sics_id': jug.jugador_id,
                                          'metodo': 'demo', 'evidencia': 'liga sintética'}))
    man = {'generado': datetime.datetime.now().isoformat(timespec='seconds'),
           'version_config': version_config(), 'sintetico': True, 'semilla': semilla,
           'aviso': 'Liga sintética: ningún número describe a un jugador real.', 'proveedores': info}
    (salida / 'manifiesto.json').write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    return man


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--salida', type=Path, default=PROCESSED)
    ap.add_argument('--semilla', type=int, default=7)
    a = ap.parse_args()
    print(json.dumps(ejecutar(a.salida, a.semilla), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
