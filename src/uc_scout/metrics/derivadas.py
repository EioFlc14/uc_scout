"""Métricas derivadas del JSON de SICS: zona, secuencia y ventana de tiempo.

Definiciones y parámetros en config/derivadas_sics.yaml, que también documenta
las convenciones del dato en que se apoyan (clip centrado, anotaciones del mismo
pase, `Pressure` como fase). Son PROPUESTA: no hay columna del CSV contra la que
verificarlas, solo coherencia interna (tests/test_derivadas.py).

Salida de `calcular`: una fila por jugador_id, una columna por métrica, en conteos
del partido (el motor los pasa a por 90 o a porcentaje).
"""
from functools import cache

import numpy as np
import pandas as pd
import yaml

from uc_scout.rutas import CONFIG

# Acciones con balón que abren o cierran una jugada del jugador. `Killer Pass`,
# `Side Balls`, `Assist` y `One-Two` no van: anotan un `Pass` que ya está.
CON_BALON = {'Pass', 'Ball Carry', 'Dribbling', 'Shot', 'Possession Lost'}
DEFENSIVAS = {'Duel Won', 'Duel Lost', 'Intercept', 'Ball Recovery'}


@cache
def config() -> dict:
    with open(CONFIG / 'derivadas_sics.yaml', encoding='utf-8') as f:
        return yaml.safe_load(f)


def nombres() -> list[str]:
    return list(config()['metricas'])


def _tiene(ev: pd.DataFrame, tag: str) -> pd.Series:
    return ev.tags.map(lambda s: tag in s)


def instante(ev: pd.DataFrame) -> pd.Series:
    """Segundo de la acción: centro del clip (ver cabecera de la config)."""
    return ev.t_ini_s + (ev.t_fin_s - ev.t_ini_s) / 2


def _duelo_def(ev):
    return ev.evento.isin(['Duel Won', 'Duel Lost']) & _tiene(ev, 'Defensive')


def _en_area(x, y, p, rival: bool):
    lo, hi = p['area_y']
    dentro_y = (y >= lo) & (y < hi)
    return (x >= 105 - p['area_x'] if rival else x < p['area_x']) & dentro_y


def _tras(ev: pd.DataFrame, accion: pd.Series, gatillo: pd.Series, ventana: float,
          mismo_equipo: bool) -> pd.Series:
    """Marca las filas `accion` que ocurren en (0, ventana] s después de algún
    `gatillo` del equipo propio (mismo_equipo) o del rival, en el mismo período."""
    cols = ['periodo', 'equipo_id', 't', 'orden']
    a = ev.loc[accion, cols].reset_index(names='fila')
    g = ev.loc[gatillo, cols].reset_index(names='fila_g')
    x = a.merge(g, on='periodo', suffixes=('', '_g'))          # pares acción × gatillo del período
    x = x[(x.fila != x.fila_g) & ((x.equipo_id == x.equipo_id_g) == mismo_equipo)]
    dt = x.t - x.t_g
    x = x[((dt > 0) & (dt <= ventana)) | ((dt == 0) & (x.orden_g < x.orden))]
    marca = pd.Series(False, index=ev.index)
    marca[x.fila.unique()] = True
    return marca


def _lado_habitual(ev: pd.DataFrame) -> pd.Series:
    """Signo del lado en que juega cada jugador (+1 / −1), por la mediana de la y
    de sus acciones propias en el partido."""
    propias = ev[~ev.es_espejo & ev.jugador_id.notna() & ev.y_ini.notna()]
    return np.sign(propias.groupby('jugador_id').y_ini.median() - 34)


def _x_habitual(ev: pd.DataFrame) -> pd.Series:
    propias = ev[~ev.es_espejo & ev.jugador_id.notna() & ev.x_ini.notna()]
    return propias.groupby('jugador_id').x_ini.median()


def _siguiente_propia(ev: pd.DataFrame, filas: pd.DataFrame, quien: str, max_s: float) -> pd.DataFrame:
    """Para cada fila, la siguiente acción con balón de `filas[quien]` en el mismo
    período y dentro de `max_s` s, si no hubo antes una acción con balón de otro."""
    on = ev.loc[ev.evento.isin(CON_BALON) & ~ev.es_espejo, ['periodo', 'orden', 't', 'jugador_id']]
    f = filas[['periodo', 'orden', 't', quien]].reset_index(names='fila')
    x = f.merge(on.reset_index(names='siguiente'), on='periodo', suffixes=('', '_s'))
    x = x[(x.orden_s > x.orden) & (x.t_s - x.t <= max_s)]
    x = x.sort_values('orden_s').groupby('fila', sort=False).first()     # la primera que sigue
    x = x[x.jugador_id == x[quien]]
    return x.reset_index()[['fila', 'siguiente']]


def calcular(ev: pd.DataFrame) -> pd.DataFrame:
    p = config()['parametros']
    ev = ev.copy()
    ev['t'] = instante(ev)
    propia = ~ev.es_espejo & ev.jugador_id.notna()
    lo, hi = p['area_y']
    ancho_area = (ev.y_ini >= lo) & (ev.y_ini < hi)
    res = {}

    def contar(mascara, rol='jugador_id'):
        return ev[mascara].groupby(rol).size()

    pase = propia & (ev.evento == 'Pass')
    preciso = _tiene(ev, 'Accurate')
    dd = propia & _duelo_def(ev)
    ganado = ev.evento == 'Duel Won'
    defensiva = propia & ev.evento.isin(DEFENSIVAS) & ~(ev.evento.isin(['Duel Won', 'Duel Lost']) & ~_duelo_def(ev))

    # --- zona: área propia (CB_001, FB_004)
    area_propia = _en_area(ev.x_ini, ev.y_ini, p, rival=False)
    res['Defensive Actions in Own Box'] = contar(defensiva & area_propia)
    res['Defensive Duels in Own Box'] = contar(dd & area_propia)
    res['Defensive Duels Won in Own Box'] = contar(dd & ganado & area_propia)

    # --- zona: fuera de la posición del central (CB_005)
    fuera = (ev.x_ini >= p['central_fuera_x']) | ~ancho_area
    res['Defensive Duels Out of Position'] = contar(dd & fuera)
    res['Defensive Duels Won Out of Position'] = contar(dd & ganado & fuera)
    res['Interceptions Out of Position'] = contar(propia & (ev.evento == 'Intercept') & fuera)

    # --- ventanas tras acción rival o propia
    centro_rival = (ev.evento == 'Side Balls') & ~ev.es_espejo
    campo_propio = ev.x_ini < p['medio_campo_x']
    tras_centro = _tras(ev, defensiva & campo_propio, centro_rival, p['tras_centro_s'], mismo_equipo=False)
    res['Defensive Actions after Opponent Cross'] = contar(tras_centro)
    res['Defensive Duels after Opponent Cross'] = contar(tras_centro & dd)
    res['Defensive Duels Won after Opponent Cross'] = contar(tras_centro & dd & ganado)

    pared_rival = (ev.evento == 'One-Two') & ~ev.es_espejo
    res['Defensive Actions after Opponent One-Two'] = contar(
        _tras(ev, defensiva, pared_rival, p['tras_pared_s'], mismo_equipo=False))

    aereo = ev.evento.isin(['Duel Won', 'Duel Lost']) & _tiene(ev, 'Aerial')
    recup = propia & (ev.evento == 'Ball Recovery')
    res['Second Ball Recoveries'] = contar(_tras(ev, recup, aereo, p['tras_aereo_s'], mismo_equipo=False)
                                           | _tras(ev, recup, aereo, p['tras_aereo_s'], mismo_equipo=True))
    perdida = (ev.evento == 'Possession Lost') & ~ev.es_espejo
    res['Duels after Team Loss'] = contar(_tras(ev, dd, perdida, p['tras_perdida_s'], mismo_equipo=True))
    res['Recoveries after Team Loss'] = contar(_tras(ev, recup, perdida, p['tras_perdida_s'], mismo_equipo=True))

    # --- pase durante una fase de presión del rival (FB_014)
    fases = ev.loc[ev.evento == 'Pressure', ['equipo_id', 'periodo', 't_ini_s', 't_fin_s']]
    x = ev.loc[pase, ['equipo_id', 'periodo', 't']].reset_index(names='fila').merge(
        fases, on='periodo', suffixes=('', '_f'))
    x = x[(x.equipo_id != x.equipo_id_f) & (x.t_ini_s <= x.t) & (x.t <= x.t_fin_s)]
    bajo = pd.Series(False, index=ev.index)
    bajo[x.fila.unique()] = True
    res['Passes under Pressure'] = contar(bajo)
    res['Accurate Passes under Pressure'] = contar(bajo & preciso)

    # --- recepciones y la acción siguiente
    recibido = pase & preciso & ev.receptor_id.notna()
    entre = (recibido & (ev.x_fin >= p['medio_campo_x']) & (ev.x_fin < 105 - p['area_x'])
             & (ev.y_fin >= lo) & (ev.y_fin < hi))
    res['Receptions between Lines'] = contar(entre, 'receptor_id')
    sig = _siguiente_propia(ev, ev[entre], 'receptor_id', p['retencion_max_s'])
    if len(sig):
        s = ev.loc[sig.siguiente].reset_index(drop=True)
        avanza = ((s.evento == 'Pass') & (s.x_fin - s.x_ini >= p['progresivo_m'])) | s.evento.isin(
            ['Ball Carry', 'Dribbling', 'Shot'])
        filas = ev.loc[sig.fila[avanza.values]]
        res['Receptions between Lines then Forward'] = filas.groupby('receptor_id').size()
    else:
        res['Receptions between Lines then Forward'] = pd.Series(dtype=int)

    # tempo (DM_008, SH_010): de cada recepción a su siguiente pase
    sig = _siguiente_propia(ev, ev[recibido], 'receptor_id', p['retencion_max_s'])
    sig = sig[ev.loc[sig.siguiente, 'evento'].values == 'Pass'] if len(sig) else sig
    if len(sig):
        dt = ev.loc[sig.siguiente, 't'].values - ev.loc[sig.fila, 't'].values
        quien = ev.loc[sig.fila, 'receptor_id'].values
        tabla = pd.DataFrame({'j': quien, 'dt': dt})
        res['Retention Seconds'] = tabla.groupby('j').dt.sum()
        res['Receptions followed by Pass'] = tabla.groupby('j').size()
    else:
        res['Retention Seconds'] = res['Receptions followed by Pass'] = pd.Series(dtype=float)
    res['Progressive Passes'] = contar(pase & preciso & (ev.x_fin - ev.x_ini >= p['progresivo_m']))

    # --- carril interior (WG_003)
    campo_rival = ev.x_ini >= p['medio_campo_x']
    res['Passes from Inside Lane'] = contar(pase & campo_rival & ancho_area)
    res['Accurate Passes from Inside Lane'] = contar(pase & preciso & campo_rival & ancho_area)
    res['Receptions in Inside Lane'] = contar(
        recibido & (ev.x_fin >= p['medio_campo_x']) & (ev.y_fin >= lo) & (ev.y_fin < hi), 'receptor_id')

    # --- lado contrario (WG_007) y mismo carril (FB_007)
    lado = _lado_habitual(ev)
    lado_rec = ev.receptor_id.map(lado)
    al_area = recibido & _en_area(ev.x_fin, ev.y_fin, p, rival=True)
    opuesto = (ev.y_ini - 34) * lado_rec <= -p['lado_margen_m']
    res['Box Receptions from Far Side'] = contar(al_area & opuesto, 'receptor_id')

    xh = _x_habitual(ev)
    mismo_lado = ev.jugador_id.map(lado) == lado_rec
    por_delante = ev.receptor_id.map(xh) > ev.jugador_id.map(xh)
    res['Same Lane Connections'] = contar(recibido & mismo_lado & por_delante)

    # --- decisiones en el área rival (ST_005)
    en_area_rival = _en_area(ev.x_ini, ev.y_ini, p, rival=True)
    accion = propia & ev.evento.isin(CON_BALON) & en_area_rival
    res['Actions in Opposite Box'] = contar(accion)
    anotado = ev[propia & ev.evento.isin(['Killer Pass', 'Assist'])]
    clave = set(zip(anotado.jugador_id, anotado.t.round()))
    productiva = accion & ((ev.evento == 'Shot') | ((ev.evento == 'Pass') & pd.Series(
        [(j, round(t)) in clave for j, t in zip(ev.jugador_id, ev.t)], index=ev.index)))
    res['Productive Actions in Opposite Box'] = contar(productiva)
    res['Losses in Opposite Box'] = contar(accion & (ev.evento == 'Possession Lost'))

    jugadores = pd.Index(sorted(set(ev.jugador_id.dropna()) | set(ev.receptor_id.dropna())), name='jugador_id')
    assert set(res) == set(nombres()), 'derivadas.py y config/derivadas_sics.yaml desincronizados'
    return pd.DataFrame({k: res[k].reindex(jugadores) for k in nombres()}, index=jugadores).fillna(0)
