"""Motor de scoring: temporada → indicadores → criterios → perfiles (§5.4, §5.18, §5.19, §5.21).

Entrada: una tabla jugador × partido de UN proveedor (§5.2: nunca se mezclan),
con `minutos`, `puesto`, las claves de jugador / liga / temporada y las columnas
que citan los indicadores.

  1. Temporada: suma de cada columna y de los minutos. Un nulo en un partido deja
     nula la columna en la temporada: un total con partidos faltantes engaña.
     Puesto de temporada = el de más minutos (config/puestos.yaml).
  2. Grupo de comparación = liga × temporada × puesto, solo jugadores con minutos
     ≥ umbral (config/filtros.yaml). Los demás no son evaluables.
  3. Indicador: valor crudo → shrinkage (Beta-Binomial / Gamma-Poisson / ninguno)
     → percentil en el grupo, invertido si "menos es mejor".
  4. Criterio = media simple de sus indicadores con sentido definido. Si falta
     alguno, el criterio queda sin dato: no se promedia lo que haya.
  5. Perfil: puntos = Σ peso × score de los criterios con dato; cobertura = Σ peso
     de esos criterios. NO se renormaliza (§5.18): "41 sobre 45".
"""
import hashlib
from dataclasses import dataclass

import numpy as np
import pandas as pd
import yaml

from uc_scout import puestos
from uc_scout.rutas import CONFIG
from uc_scout.scoring.estadistica import (encoger_proporcion, encoger_tasa, percentil,
                                          prior_proporcion, prior_tasa)


def _yaml(nombre: str) -> dict:
    with open(CONFIG / nombre, encoding='utf-8') as f:
        return yaml.safe_load(f)


def version_config() -> str:
    """Huella de todo config/: cada resultado dice con qué configuración se hizo (§5.7)."""
    h = hashlib.sha1()
    for p in sorted(CONFIG.glob('*.yaml')):
        h.update(p.name.encode() + p.read_bytes())
    return h.hexdigest()[:12]


def perfil_defecto(puesto: str) -> str:
    """`<puesto>_defecto` (§8), con la grafía de los perfil_id de §3.4 (dos_altura, tres_altura)."""
    base = {'2 altura': 'dos_altura', '3 altura': 'tres_altura'}.get(puesto, puesto.lower())
    return f'{base}_defecto'


@dataclass
class Resultado:
    indicadores: pd.DataFrame
    criterios: pd.DataFrame
    perfiles: pd.DataFrame


def columnas_usadas(cfg: dict) -> set[str]:
    return {i[k] for c in cfg['criterios'].values() for i in c['indicadores']
            for k in ('num', 'den', 'resta') if k in i}


def temporada(partidos: pd.DataFrame, jugador: str, liga: str, temp: str,
              columnas: set[str], minutos_puesto: pd.DataFrame | None = None) -> pd.DataFrame:
    """Suma de temporada por jugador × liga × temporada.

    `minutos_puesto`: minutos por puesto (claves + puesto + minutos). Por defecto sale
    de la columna `puesto` de cada partido; Wyscout pasa el reparto de
    puestos.minutos_por_puesto_wyscout, porque un partido puede tener varios.
    """
    claves = [jugador, liga, temp]
    cols = sorted(columnas & set(partidos.columns))
    g = partidos.groupby(claves)
    t = g[cols].sum(min_count=1)
    t = t.mask(g[cols].apply(lambda d: d.isna().any()))   # un nulo anula la temporada
    t['minutos'] = g.minutos.sum()
    t['partidos'] = g.size()
    if minutos_puesto is None:
        minutos_puesto = partidos[claves + ['puesto', 'minutos']]
    mp = minutos_puesto.dropna(subset=['puesto'])
    if len(mp):
        pt = puestos.puesto_temporada(mp, claves).set_index(claves)
        t = t.join(pt[['puesto', 'cuota']].rename(columns={'cuota': 'cuota_puesto'}))
    else:
        t['puesto'], t['cuota_puesto'] = None, np.nan
    return t.reset_index().rename(columns={jugador: 'jugador', liga: 'liga', temp: 'temporada'})


def _valor_indicador(g: pd.DataFrame, ind: dict, modelo: set[str]):
    """Devuelve (crudo, encogido) para las filas del grupo."""
    e90 = g.minutos / 90
    num = g[ind['num']].astype(float)
    if ind['tipo'] == 'proporcion':
        den = g[ind['den']].astype(float)
        crudo = num / den.where(den > 0)
        ok = num.notna() & den.notna()
        if (den[ok] > 0).sum() == 0:
            return crudo, crudo
        pr = prior_proporcion(num[ok], den[ok])
        # sin intentos (den = 0), el encogido es la media del grupo: no hay dato propio
        enc = pd.Series(np.nan, index=g.index)
        enc[ok] = encoger_proporcion(num[ok], den[ok], pr)
        return crudo, enc
    if ind['tipo'] == 'diferencia_por90':
        crudo = (num - g[ind['resta']].astype(float)) / e90
        return crudo, crudo
    crudo = num / e90
    if ind['num'] in modelo:                       # métrica de modelo: sin shrinkage (§5.21)
        return crudo, crudo
    ok = num.notna()
    if ok.sum() == 0:
        return crudo, crudo
    pr = prior_tasa(num[ok], e90[ok])
    enc = pd.Series(np.nan, index=g.index)
    enc[ok] = encoger_tasa(num[ok], e90[ok], pr)
    return crudo, enc


def puntuar(temp: pd.DataFrame, proveedor: str, umbral_minutos: float | None = None) -> Resultado:
    cfg = _yaml(f'indicadores_{proveedor}.yaml')
    mapeo = _yaml(f'mapeo_{proveedor}.yaml')['criterios']
    perfiles = _yaml('perfiles.yaml')['perfiles']
    criterios_cat = _yaml('criterios.yaml')['puestos']
    if umbral_minutos is None:
        umbral_minutos = _yaml('filtros.yaml')['umbral_minutos']['minimo']
    modelo = set(cfg.get('metricas_modelo') or [])
    version = version_config()

    t = temp.copy()
    t['evaluable'] = t.puesto.notna() & (t.minutos >= umbral_minutos)
    ev = t[t.evaluable]
    grupos = ['liga', 'temporada', 'puesto']

    # ---- indicadores
    filas = []
    for (liga, temp_, puesto), g in ev.groupby(grupos):
        ids_puesto = {c['id'] for c in criterios_cat[puesto]['criterios']}
        for cid in sorted(ids_puesto & set(cfg['criterios'])):
            for ind in cfg['criterios'][cid]['indicadores']:
                crudo, enc = _valor_indicador(g, ind, modelo)
                sentido = ind.get('sentido', 'mas')
                pct = percentil(enc.dropna(), menos_es_mejor=(sentido == 'menos')) \
                    .reindex(g.index) if sentido != 'sin_definir' else pd.Series(np.nan, index=g.index)
                filas.append(pd.DataFrame({
                    'jugador': g.jugador, 'liga': liga, 'temporada': temp_, 'puesto': puesto,
                    'criterio_id': cid, 'indicador': ind['id'], 'sentido': sentido,
                    'valor': crudo, 'valor_encogido': enc, 'percentil': pct,
                    'tamano_grupo': len(g)}))
    ind_df = pd.concat(filas, ignore_index=True) if filas else pd.DataFrame(
        columns=['jugador', 'liga', 'temporada', 'puesto', 'criterio_id', 'indicador', 'sentido',
                 'valor', 'valor_encogido', 'percentil', 'tamano_grupo'])

    # ---- criterios: todos los del puesto, con su estado
    puntuables = ind_df[ind_df.sentido != 'sin_definir']
    sc = puntuables.groupby(['jugador', 'liga', 'temporada', 'criterio_id']).percentil \
        .agg(lambda s: s.mean() if s.notna().all() else np.nan).rename('score')
    filas = []
    for _, j in ev.iterrows():
        for c in criterios_cat[j.puesto]['criterios']:
            cid = c['id']
            if mapeo[cid]['fidelidad'] == 'no mide':
                estado, s = 'no_mide', np.nan
            elif cid not in cfg['criterios']:
                estado, s = 'sin_indicadores_aun', np.nan
            else:
                s = sc.get((j.jugador, j.liga, j.temporada, cid), np.nan)
                estado = 'medido' if pd.notna(s) else 'sin_dato'
            filas.append({'jugador': j.jugador, 'liga': j.liga, 'temporada': j.temporada,
                          'puesto': j.puesto, 'criterio_id': cid, 'score': s, 'estado': estado,
                          'fidelidad': mapeo[cid]['fidelidad']})
    cri_df = pd.DataFrame(filas)

    # ---- perfiles del puesto + el vector por defecto (§5.19)
    filas = []
    for (jug, liga, temp_, puesto), g in cri_df.groupby(['jugador', 'liga', 'temporada', 'puesto']):
        s = g.set_index('criterio_id').score
        vectores = {pid: p['pesos'] for pid, p in perfiles.items() if p['puesto'] == puesto}
        vectores[perfil_defecto(puesto)] = {
            c['id']: c['peso_defecto'] for c in criterios_cat[puesto]['criterios']}
        for pid, w in vectores.items():
            w = pd.Series(w)
            con = s.reindex(w.index).notna()
            filas.append({'jugador': jug, 'liga': liga, 'temporada': temp_, 'puesto': puesto,
                          'perfil': pid, 'puntos': float((w[con] * s.reindex(w.index)[con]).sum()),
                          'cobertura': float(w[con].sum())})
    per_df = pd.DataFrame(filas)

    for d in (ind_df, cri_df, per_df):
        d['proveedor'] = proveedor
        d['version_config'] = version
    return Resultado(ind_df, cri_df, per_df)
