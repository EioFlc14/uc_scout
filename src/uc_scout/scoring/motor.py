"""Motor de scoring: temporada → indicadores → criterios → perfiles (§5.4, §5.18, §5.19, §5.21).

Entrada: una tabla jugador × partido de UN proveedor (§5.2: nunca se mezclan),
con `minutos`, `puesto`, las claves de jugador / liga / temporada y las columnas
que citan los indicadores.

  1. Temporada: suma de cada columna y de los minutos. Un nulo en un partido deja
     nula la columna en la temporada: un total con partidos faltantes engaña.
     Puesto de temporada = el de más minutos (config/puestos.yaml).
  2. Grupo de comparación = liga × temporada × puesto. Entran todos los jugadores
     con puesto y algún minuto: sin umbral de minutos por defecto (decidido el
     2026-10-08); el filtro de minutos es del dashboard, a demanda. La corrección
     por poca muestra (paso 3) acerca a la media a quien jugó poco. Si
     config/filtros.yaml activa `umbral_minutos`, quien no llega no es evaluable.
  3. Indicador: valor crudo → shrinkage (Beta-Binomial / Gamma-Poisson / ninguno;
     ninguno también para `cociente`, una razón que no es tasa de éxito)
     → percentil en el grupo, invertido si "menos es mejor".
  4. Criterio = media simple de sus indicadores con sentido definido. Si a UN
     jugador le falta alguno, su criterio queda sin dato: no se promedia lo que haya.
     Si el indicador no tiene dato en NINGÚN jugador del grupo (la liga no trae la
     columna) y el proveedor declara `hueco_de_grupo: quitar_indicador` (Wyscout,
     decidido el 2026-10-31), sale del criterio en ese grupo y el criterio se calcula
     con los demás (`hueco_grupo` en la tabla de indicadores).
  5. Perfil: los criterios que el proveedor no mide (`no mide` en su mapeo) se
     conocen de antemano y salen del vector; el peso del club se reparte en
     proporción entre los que sí mide, por perfil y por proveedor (§5.18).
     Lo mismo, dentro de cada grupo, con los criterios que no tienen dato en NINGÚN
     jugador del grupo (la liga no trae la columna, o no hay JSON de esa liga): es
     un hueco del grupo, no del jugador, y se sabe antes de mirar a nadie
     (decidido el 2026-10-25). Así 50 sigue siendo el jugador promedio del grupo.
     puntos = Σ peso ajustado × score de los criterios con dato; un hueco de UN
     jugador cuenta 0 y baja su cobertura = Σ peso ajustado de sus criterios con
     dato (1 si tiene todo lo que tiene el grupo). `peso_grupo` es la parte del
     vector del proveedor con dato en el grupo; `peso_medible`, la parte del vector
     original del club que el proveedor puede medir.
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


def repartir(pesos: dict, medibles: set[str]) -> tuple[pd.Series, float]:
    """Vector del club sin los criterios que el proveedor no mide, vuelto a sumar 1 (§5.18).

    Devuelve (pesos ajustados, fracción del vector original que es medible).
    """
    w = pd.Series(pesos, dtype=float)
    base = w[w.index.isin(medibles)]
    return base / base.sum(), float(base.sum())


def vectores_puesto(puesto: str, perfiles: dict, medibles: set[str]) -> dict:
    """Perfiles del puesto + `<puesto>_defecto`, ya ajustados a lo medible.

    El defecto es la media simple de los vectores ajustados de los perfiles: así
    sigue valiendo que su score es la media de los scores de perfil (§5.19).
    """
    v = {pid: repartir(p['pesos'], medibles) for pid, p in perfiles.items()
         if p['puesto'] == puesto}
    w = pd.concat([w for w, _ in v.values()], axis=1).fillna(0).mean(axis=1)
    v[perfil_defecto(puesto)] = (w, float(np.mean([m for _, m in v.values()])))
    return v


def vectores_grupo(vectores: dict, disponibles: set[str]) -> dict:
    """Los vectores de `vectores_puesto` sin los criterios que no tienen dato en
    ningún jugador del grupo, vueltos a sumar 1, y la parte de cada vector que
    queda. El defecto se rehace como media de los perfiles ya ajustados, igual que
    en `vectores_puesto`, para que siga siendo la media de sus scores (§5.19)."""
    out, ajustados = {}, []
    defecto = next(pid for pid in vectores if pid.endswith('_defecto'))
    for pid, (w, medible) in vectores.items():
        if pid == defecto:
            continue
        base = w[w.index.isin(disponibles)]
        parte = float(base.sum())
        w2 = base / parte if parte > 0 else w
        out[pid] = (w2, medible, parte)
        ajustados.append((w2, parte))
    wd = pd.concat([w for w, _ in ajustados], axis=1).fillna(0).mean(axis=1)
    out[defecto] = (wd, vectores[defecto][1], float(np.mean([p for _, p in ajustados])))
    return out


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
    if ind['tipo'] == 'cociente':                 # razón que no es tasa de éxito: sin shrinkage
        den = g[ind['den']].astype(float)
        crudo = num / den.where(den > 0)
        return crudo, crudo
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
        u = _yaml('filtros.yaml')['umbral_minutos']
        umbral_minutos = u['minimo'] if u.get('activo') else 0
    modelo = set(cfg.get('metricas_modelo') or [])
    version = version_config()

    t = temp.copy()
    # con 0 minutos no hay tasa por 90 que calcular
    t['evaluable'] = t.puesto.notna() & (t.minutos > 0) & (t.minutos >= umbral_minutos)
    ev = t[t.evaluable]
    grupos = ['liga', 'temporada', 'puesto']

    # ---- indicadores. Se juntan arrays y se arma una sola tabla al final: con la
    # carrera entera de Wyscout son decenas de miles de grupo × indicador, y una
    # tabla por cada uno se llevaba la mitad del tiempo del pipeline.
    COLS_IND = ['jugador', 'liga', 'temporada', 'puesto', 'criterio_id', 'indicador', 'sentido',
                'valor', 'valor_encogido', 'percentil', 'tamano_grupo']
    partes = []
    for (liga, temp_, puesto), g in ev.groupby(grupos):
        ids_puesto = {c['id'] for c in criterios_cat[puesto]['criterios']}
        jug = g.jugador.to_numpy()
        for cid in sorted(ids_puesto & set(cfg['criterios'])):
            for ind in cfg['criterios'][cid]['indicadores']:
                crudo, enc = _valor_indicador(g, ind, modelo)
                sentido = ind.get('sentido', 'mas')
                pct = percentil(enc.dropna(), menos_es_mejor=(sentido == 'menos')) \
                    .reindex(g.index) if sentido != 'sin_definir' else pd.Series(np.nan, index=g.index)
                partes.append((jug, liga, temp_, puesto, cid, ind['id'], sentido,
                               crudo.to_numpy(float), enc.to_numpy(float), pct.to_numpy(float),
                               bool(crudo.isna().all())))
    if partes:
        n = [len(x[0]) for x in partes]
        ind_df = pd.DataFrame({
            'jugador': np.concatenate([x[0] for x in partes]),
            **{c: np.repeat([x[i] for x in partes], n) for i, c in enumerate(COLS_IND[1:7], 1)},
            **{c: np.concatenate([x[i] for x in partes]) for i, c in enumerate(COLS_IND[7:10], 7)},
            'tamano_grupo': np.repeat(n, n),
            'hueco_grupo': np.repeat([x[10] for x in partes], n)})
    else:
        ind_df = pd.DataFrame(columns=COLS_IND + ['hueco_grupo'])

    # ---- criterios: todos los del puesto, con su estado. Con `hueco_de_grupo:
    # quitar_indicador` (Wyscout), un indicador sin dato en NINGÚN jugador del grupo
    # (la liga no trae la columna) sale del criterio en ese grupo y el criterio se
    # calcula con los demás (2026-10-31); si se le caen todos, es hueco del grupo y
    # su peso se reparte (§5.18). Por defecto (SICS) el criterio entero queda sin
    # dato: sus criterios de zona y secuencia no se miden sin las derivadas del JSON.
    claves = ['jugador', 'liga', 'temporada', 'criterio_id']
    usar = ind_df.sentido != 'sin_definir'
    if cfg.get('hueco_de_grupo', 'anular_criterio') == 'quitar_indicador':
        usar &= ~ind_df.hueco_grupo.astype(bool)
    pc = ind_df[usar].groupby(claves).percentil
    sc = pc.mean().where(pc.count() == pc.size()).rename('score')   # si falta un indicador, sin dato
    cat = pd.DataFrame([(p, c['id']) for p, b in criterios_cat.items() for c in b['criterios']],
                       columns=['puesto', 'criterio_id'])
    cri_df = ev[['jugador', 'liga', 'temporada', 'puesto']].merge(cat, on='puesto', how='left') \
        .merge(sc.reset_index(), on=claves, how='left')
    cri_df['fidelidad'] = cri_df.criterio_id.map({k: v['fidelidad'] for k, v in mapeo.items()})
    no_mide = cri_df.fidelidad == 'no mide'
    sin_ind = ~no_mide & ~cri_df.criterio_id.isin(set(cfg['criterios']))
    cri_df.loc[no_mide | sin_ind, 'score'] = np.nan
    cri_df['estado'] = np.select([no_mide, sin_ind, cri_df.score.notna()],
                                 ['no_mide', 'sin_indicadores_aun', 'medido'], 'sin_dato')
    cri_df = cri_df[['jugador', 'liga', 'temporada', 'puesto', 'criterio_id', 'score', 'estado', 'fidelidad']]

    # ---- perfiles del puesto + el vector por defecto (§5.19), ajustados a lo medible
    # y a lo que tiene dato en el grupo. Por grupo, matriz jugador × criterio.
    medibles = {cid for cid, m in mapeo.items() if m['fidelidad'] != 'no mide'}
    partes = []
    for (liga, temp_, puesto), gg in cri_df.groupby(grupos):
        m = gg.pivot(index='jugador', columns='criterio_id', values='score')
        disp = set(gg.criterio_id[gg.estado == 'medido'])
        for pid, (w, medible, parte) in vectores_grupo(vectores_puesto(puesto, perfiles, medibles), disp).items():
            x = m.reindex(columns=w.index)
            partes.append(pd.DataFrame({
                'jugador': m.index, 'liga': liga, 'temporada': temp_, 'puesto': puesto, 'perfil': pid,
                'puntos': x.fillna(0).to_numpy() @ w.to_numpy(),
                'cobertura': np.minimum(1.0, x.notna().to_numpy() @ w.to_numpy()),
                'peso_grupo': parte, 'peso_medible': medible}))
    per_df = pd.concat(partes, ignore_index=True) if partes else pd.DataFrame(
        columns=['jugador', 'liga', 'temporada', 'puesto', 'perfil', 'puntos', 'cobertura',
                 'peso_grupo', 'peso_medible'])

    for d in (ind_df, cri_df, per_df):
        d['proveedor'] = proveedor
        d['version_config'] = version
    return Resultado(ind_df, cri_df, per_df)
