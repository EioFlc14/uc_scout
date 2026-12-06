"""Lectura de data/processed/ y del catálogo para el dashboard (§5.13).

Sin Streamlit: se puede probar y reutilizar. El dashboard no recalcula scores:
lee lo que escribió el pipeline y solo filtra, ordena y une.
"""
import json
import os
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import pandas as pd

from uc_scout.rutas import PROCESSED
from uc_scout.scoring.motor import _yaml as _leer_yaml
from uc_scout.scoring.motor import perfil_defecto, vectores_grupo, vectores_puesto

# Carpeta de scores: data/processed/, o la que diga UC_SCOUT_PROCESSED (tests)
CARPETA = Path(os.environ.get('UC_SCOUT_PROCESSED', PROCESSED))
PROVEEDORES = {'sics': 'SICS', 'wyscout': 'Wyscout'}
ESTADOS = {'medido': 'Medido', 'sin_dato': 'Sin dato en este jugador',
           'no_mide': 'El proveedor no lo mide', 'sin_indicadores_aun': 'Sin indicadores aún'}


@cache
def _yaml(nombre: str) -> dict:
    """La config no cambia mientras corre el dashboard: se lee una vez."""
    return _leer_yaml(nombre)


@dataclass
class Datos:
    proveedor: str
    indicadores: pd.DataFrame
    criterios: pd.DataFrame
    perfiles: pd.DataFrame
    jugadores: pd.DataFrame
    temporada: pd.DataFrame
    partidos: pd.DataFrame | None = None


# Pesos de liga de la pestaña Configuración del dashboard (2026-12-06). Archivo local,
# fuera de git y de config/: sobrevive a recargar la página y a reiniciar el
# dashboard, y no toca los pesos oficiales ni la huella de config/. Guarda los dos
# juegos, con todas las ligas:
#   {"pesos_club": {liga: peso}, "pesos_actualizados": {liga: peso}}
# `pesos_club` es copia de config/pesos_contexto.yaml, que sigue mandando: se
# reescribe con lo que diga ese archivo cada vez que se guarda.
def _archivo_pesos(carpeta: Path) -> Path:
    return carpeta / 'pesos_liga_dashboard.json'


def pesos_liga_guardados(carpeta: Path = CARPETA) -> dict[str, float]:
    """Los pesos actualizados guardados, o {} si no hay archivo o está roto."""
    f = _archivo_pesos(carpeta)
    if not f.exists():
        return {}
    try:
        datos = json.loads(f.read_text(encoding='utf-8'))
        return {k: float(v) for k, v in datos.get('pesos_actualizados', {}).items()}
    except (ValueError, AttributeError, TypeError):
        return {}          # archivo roto: se ignora y vuelven los del club


def guardar_pesos_liga(club: dict[str, float], actualizados: dict[str, float],
                       carpeta: Path = CARPETA) -> None:
    _archivo_pesos(carpeta).write_text(
        json.dumps({'pesos_club': club, 'pesos_actualizados': actualizados}, ensure_ascii=False, indent=2),
        encoding='utf-8')


def manifiesto(carpeta: Path = CARPETA) -> dict:
    p = carpeta / 'manifiesto.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}


def disponibles(carpeta: Path = CARPETA) -> list[str]:
    return [p for p in PROVEEDORES if (carpeta / f'{p}_perfiles.parquet').exists()]


def cargar(proveedor: str, carpeta: Path = CARPETA) -> Datos:
    def leer(nivel):
        d = pd.read_parquet(carpeta / f'{proveedor}_{nivel}.parquet')
        for c in ('jugador', 'jugador_id'):
            if c in d:
                d[c] = d[c].astype(str)
        return d
    pp = leer('partidos') if (carpeta / f'{proveedor}_partidos.parquet').exists() else None
    return Datos(proveedor, leer('indicadores'), leer('criterios'), leer('perfiles'),
                 leer('jugadores'), leer('temporada'), pp)


@cache
def mercado_wyscout_por_sics(carpeta: Path = CARPETA) -> pd.DataFrame:
    """Valor, contrato y pie del export de liga de Wyscout, indexados por el id de
    SICS del mismo jugador (enlaces resueltos de la tabla maestra)."""
    p = carpeta / 'wyscout_jugadores.parquet'
    cols = ['valor_eur', 'contrato_hasta', 'pie']
    if not p.exists():
        return pd.DataFrame(columns=cols)
    j = pd.read_parquet(p)
    if not set(cols) <= set(j.columns):
        return pd.DataFrame(columns=cols)
    m = maestra(carpeta)
    m = m[m.sics_id.notna() & m.metodo.isin(['auto', 'manual'])]
    # Si un jugador de SICS enlaza con dos filas de Wyscout, se queda la que más datos
    # de mercado trae.
    x = m.merge(j.drop_duplicates('jugador_id'), left_on='jugador_wyscout', right_on='jugador_id')
    x = x.assign(_n=x[cols].notna().sum(axis=1)).sort_values('_n', ascending=False, kind='stable')
    out = x.drop_duplicates('sics_id').set_index('sics_id')[cols]
    return out


def maestra(carpeta: Path = CARPETA) -> pd.DataFrame:
    p = carpeta / 'maestra.parquet'
    return pd.read_parquet(p) if p.exists() else pd.DataFrame(columns=['jugador_wyscout', 'sics_id', 'metodo'])


def en_los_otros(proveedor: str, jugador: str, m: pd.DataFrame) -> list[str]:
    """Ids del mismo jugador en el otro proveedor, por la tabla maestra (§4.6).
    Solo enlaces resueltos: un `conflicto` no se enlaza."""
    ok = m[m.sics_id.notna()]
    if proveedor == 'sics':
        r = ok[ok.sics_id == jugador].jugador_wyscout.astype(str)
        return sorted(r)
    else:
        return list(ok[ok.jugador_wyscout == jugador].sics_id.astype(str))


def lado_a_lado(a: Datos, ja: str, b: Datos, jb: str, temporada: str) -> pd.DataFrame:
    """Score por criterio del mismo jugador en dos proveedores, en columnas
    separadas. NUNCA se promedian (§5.2): cada uno es relativo a su propio grupo,
    medido con su propio dato. Para el otro proveedor se toma su fila de esa
    temporada con más minutos."""
    def fila(d, j):
        t = d.temporada[(d.temporada.jugador == j) & (d.temporada.temporada == temporada)]
        if t.empty:
            return None
        t = t.sort_values('minutos').iloc[-1]
        c = d.criterios[(d.criterios.jugador == j) & (d.criterios.liga == t.liga)
                        & (d.criterios.temporada == temporada)]
        return t, c.set_index('criterio_id')
    fa, fb = fila(a, ja), fila(b, jb)
    if fa is None or fb is None:
        return pd.DataFrame()
    cat = catalogo()['criterios']
    ids = list(dict.fromkeys(list(fa[1].index) + list(fb[1].index)))
    out = pd.DataFrame({'criterio_id': ids, 'criterio': [cat[c]['nombre'] for c in ids]})
    for (t, c), d in ((fa, a), (fb, b)):
        nom = PROVEEDORES[d.proveedor]
        out[nom] = out.criterio_id.map(c.score)
        out[f'{nom} · estado'] = out.criterio_id.map(c.estado).map(ESTADOS)
    out.attrs['contexto'] = {PROVEEDORES[d.proveedor]: f'{t.liga} · {t.puesto} · {t.minutos:.0f} min'
                             for (t, _), d in ((fa, a), (fb, b))}
    return out


@cache
def catalogo() -> dict:
    """criterio_id → {nombre, puesto}; puesto → [criterio_id] en el orden del club."""
    cri = _yaml('criterios.yaml')['puestos']
    nombres = {c['id']: {'nombre': c['nombre'], 'puesto': p} for p, b in cri.items() for c in b['criterios']}
    orden = {p: [c['id'] for c in b['criterios']] for p, b in cri.items()}
    return {'criterios': nombres, 'orden': orden}


def perfiles_de(puesto: str) -> dict[str, str]:
    """perfil_id → nombre para mostrar; el de por defecto primero."""
    per = _yaml('perfiles.yaml')['perfiles']
    out = {perfil_defecto(puesto): 'Por defecto · media de los perfiles'}
    out.update({pid: p['nombre'] for pid, p in per.items() if p['puesto'] == puesto})
    return out


@cache
def medibles(proveedor: str) -> frozenset[str]:
    m = _yaml(f'mapeo_{proveedor}.yaml')['criterios']
    return frozenset(c for c, v in m.items() if v['fidelidad'] != 'no mide')


def vector(proveedor: str, puesto: str, perfil: str) -> tuple[pd.Series, float]:
    """Pesos del perfil ya ajustados a lo que mide el proveedor (§5.18) y la
    fracción del vector original que es medible."""
    per = _yaml('perfiles.yaml')['perfiles']
    return vectores_puesto(puesto, per, medibles(proveedor))[perfil]


def sin_dato_grupo(d: Datos, liga: str, temporada: str, puesto: str) -> list[str]:
    """Criterios medibles por el proveedor que no tienen dato en ningún jugador del
    grupo (p. ej. sin JSON de esa liga): su peso se reparte, como lo no medible."""
    c = d.criterios[(d.criterios.liga == liga) & (d.criterios.temporada == temporada)
                    & (d.criterios.puesto == puesto) & (d.criterios.estado != 'no_mide')]
    con = set(c[c.estado == 'medido'].criterio_id)
    return [x for x in catalogo()['orden'][puesto] if x in set(c.criterio_id) - con]


def pesos_originales(puesto: str, perfil: str) -> pd.Series:
    per = _yaml('perfiles.yaml')['perfiles']
    if perfil in per:
        return pd.Series(per[perfil]['pesos'], dtype=float)
    vs = [pd.Series(p['pesos'], dtype=float) for p in per.values() if p['puesto'] == puesto]
    return pd.concat(vs, axis=1).mean(axis=1)


def ranking(d: Datos, liga: str, temporada: str, puesto: str, perfil: str) -> pd.DataFrame:
    p = d.perfiles[(d.perfiles.liga == liga) & (d.perfiles.temporada == temporada)
                   & (d.perfiles.puesto == puesto) & (d.perfiles.perfil == perfil)]
    t = d.temporada[['jugador', 'liga', 'temporada', 'minutos', 'partidos']]
    r = (p.merge(t, on=['jugador', 'liga', 'temporada'], how='left')
          .merge(d.jugadores, left_on='jugador', right_on='jugador_id', how='left'))
    r['nombre'] = r.nombre.fillna(r.jugador)
    if d.proveedor == 'sics':
        # Valor, contrato y pie del export de liga de Wyscout, por la tabla maestra.
        # Es dato de mercado, no una métrica: no mezcla scores entre proveedores (§5.2).
        r = r.merge(mercado_wyscout_por_sics(), left_on='jugador', right_index=True, how='left')
    for c in ('valor_eur', 'contrato_hasta', 'pie', 'edad'):
        if c not in r:
            r[c] = pd.NaT if c == 'contrato_hasta' else pd.NA
    r['valor_eur'] = pd.to_numeric(r.valor_eur, errors='coerce')
    r['contrato_hasta'] = pd.to_datetime(r.contrato_hasta, errors='coerce')
    if 'anio_nacimiento' in r:   # SICS: año de nacimiento; Wyscout: la edad del export
        r['edad'] = pd.to_numeric(r.edad, errors='coerce').fillna(
            pd.to_numeric(temporada, errors='coerce') - r.anio_nacimiento)
    r = r.sort_values('puntos', ascending=False).reset_index(drop=True)
    r.insert(0, 'posicion', r.index + 1)
    return r


def ranking_entre_ligas(d: Datos, temporada: str, puesto: str, perfil: str,
                        cfg: dict | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Ranking de un puesto juntando ligas, por score ajustado (§5.4). Solo entran
    las ligas con factor; las demás se devuelven aparte, con el motivo.

    `cfg`: pesos_contexto con otros factores de liga (la pestaña Configuración del
    dashboard); por defecto, los del club en config/pesos_contexto.yaml."""
    from uc_scout.scoring import contexto
    p = d.perfiles[(d.perfiles.temporada == temporada) & (d.perfiles.puesto == puesto)]
    partes = [ranking(d, l, temporada, puesto, perfil) for l in sorted(p.liga.unique())]
    if not partes:
        return pd.DataFrame(), []
    r = pd.concat(partes, ignore_index=True).drop(columns='posicion')
    j = d.jugadores.drop_duplicates('jugador_id').set_index('jugador_id')
    eq = j.equipo if 'equipo' in j else None
    la = j.liga_actual if 'liga_actual' in j else None     # ascendidos/descendidos (Wyscout de liga)
    r = contexto.ajustar(r, d.proveedor, eq, cfg=cfg, ligas_actuales=la)
    fuera = contexto.ligas_sin_factor(p, d.proveedor, cfg=cfg)
    r = r[r.puntos_ajustados.notna()].sort_values('puntos_ajustados', ascending=False).reset_index(drop=True)
    r.insert(0, 'posicion', r.index + 1)
    return r, fuera


def pesos_grupo(d: Datos, liga: str | None, temporada: str, puesto: str, perfil: str) -> pd.DataFrame:
    """Cómo se reparte el vector del club en un grupo (§5.18): peso del club, peso
    aplicado y, si no cuenta, por qué. Con `liga=None` (varias ligas), solo el
    reparto de lo que el proveedor no mide; lo que falta en cada liga varía."""
    per = _yaml('perfiles.yaml')['perfiles']
    vs = vectores_puesto(puesto, per, medibles(d.proveedor))
    hueco = set()
    if liga is not None:
        c = d.criterios[(d.criterios.liga == liga) & (d.criterios.temporada == temporada)
                        & (d.criterios.puesto == puesto)]
        con = set(c[c.estado == 'medido'].criterio_id)
        hueco = set(c[c.estado != 'no_mide'].criterio_id) - con
        vs = vectores_grupo(vs, con)
    w = vs[perfil][0]
    orig = pesos_originales(puesto, perfil)
    cat = catalogo()['criterios']
    med = medibles(d.proveedor)
    filas = []
    for cid in catalogo()['orden'][puesto]:
        motivo = ('El proveedor no lo mide' if cid not in med else
                  'Sin dato en esta liga' if cid in hueco else '')
        filas.append({'criterio': cat[cid]['nombre'], 'peso_club': float(orig.get(cid, 0)),
                      'peso_aplicado': float(w.get(cid, 0)) if not motivo else 0.0, 'motivo': motivo})
    return pd.DataFrame(filas).sort_values(['peso_aplicado', 'peso_club'], ascending=False).reset_index(drop=True)


def ficha_criterios(d: Datos, jugador: str, liga: str, temporada: str, perfil: str) -> pd.DataFrame:
    c = d.criterios[(d.criterios.jugador == jugador) & (d.criterios.liga == liga)
                    & (d.criterios.temporada == temporada)].copy()
    if c.empty:
        return c
    puesto = c.puesto.iloc[0]
    per = _yaml('perfiles.yaml')['perfiles']
    con = set(d.criterios[(d.criterios.liga == liga) & (d.criterios.temporada == temporada)
                          & (d.criterios.puesto == puesto) & (d.criterios.estado == 'medido')].criterio_id)
    w = vectores_grupo(vectores_puesto(puesto, per, medibles(d.proveedor)), con)[perfil][0]
    orig = pesos_originales(puesto, perfil)
    cat = catalogo()['criterios']
    c['criterio'] = c.criterio_id.map(lambda x: cat[x]['nombre'])
    c['peso_club'] = c.criterio_id.map(orig).fillna(0)
    c['peso_aplicado'] = c.criterio_id.map(w).fillna(0)
    c['estado_txt'] = c.estado.map(ESTADOS)
    orden = {cid: i for i, cid in enumerate(catalogo()['orden'][puesto])}
    return c.sort_values('criterio_id', key=lambda s: s.map(orden)).reset_index(drop=True)


def ficha_indicadores(d: Datos, jugador: str, liga: str, temporada: str, criterio: str) -> pd.DataFrame:
    i = d.indicadores
    return i[(i.jugador == jugador) & (i.liga == liga) & (i.temporada == temporada)
             & (i.criterio_id == criterio)].reset_index(drop=True)


def columnas_criterio(proveedor: str, criterio: str) -> list[str]:
    ind = _yaml(f'indicadores_{proveedor}.yaml')['criterios'].get(criterio, {}).get('indicadores', [])
    return list(dict.fromkeys(i[k] for i in ind for k in ('num', 'den', 'resta') if k in i))


def traza(d: Datos, jugador: str, liga: str, temporada: str, criterio: str) -> pd.DataFrame:
    """Los partidos que componen el score de un criterio, con las columnas crudas
    de sus indicadores y la suma de temporada al final (§5.15)."""
    if d.partidos is None:
        return pd.DataFrame()
    p = d.partidos[(d.partidos.jugador == jugador) & (d.partidos.liga == liga)
                   & (d.partidos.temporada == temporada)]
    cols = [c for c in columnas_criterio(d.proveedor, criterio) if c in p]
    base = [c for c in ('partido', 'fecha', 'minutos', 'puesto', 'origen_puesto') if c in p and p[c].notna().any()]
    t = p[base + cols].sort_values('fecha' if 'fecha' in base else 'partido').reset_index(drop=True)
    total = {c: t[c].sum(min_count=1) for c in ['minutos'] + cols}
    total['partido'] = 'TOTAL TEMPORADA'
    return pd.concat([t, pd.DataFrame([total])], ignore_index=True)


@cache
def cobertura_perfiles() -> pd.DataFrame:
    """Por perfil y proveedor: qué parte del vector del club se mide, se aproxima o
    queda sin dato (§4.10). Sale de la configuración, no de los datos."""
    per = _yaml('perfiles.yaml')['perfiles']
    filas = []
    for pid, p in per.items():
        fila = {'perfil': p['nombre'], 'puesto': p['puesto']}
        for prov, nom in PROVEEDORES.items():
            m = _yaml(f'mapeo_{prov}.yaml')['criterios']
            ind = _yaml(f'indicadores_{prov}.yaml')['criterios']
            for f in ('mide', 'aproxima'):
                fila[f'{nom} · {f}'] = sum(w for c, w in p['pesos'].items()
                                           if c in ind and m[c]['fidelidad'] == f)
            fila[f'{nom} · sin dato'] = 1 - fila[f'{nom} · mide'] - fila[f'{nom} · aproxima']
        filas.append(fila)
    return pd.DataFrame(filas)
