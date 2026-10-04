"""Asignación de puesto del club desde el código de posición del proveedor (§5.21).

Tabla en config/puestos.yaml. Un código desconocido no se adivina: queda sin
puesto y se reporta.

  · puesto por partido: el del código (en Wyscout, puede haber varios);
  · puesto de temporada: el de más minutos.
"""
from functools import cache

import pandas as pd
import yaml

from uc_scout.rutas import CONFIG


@cache
def tabla() -> dict:
    with open(CONFIG / 'puestos.yaml', encoding='utf-8') as f:
        t = yaml.safe_load(f)
    for prov in ('wyscout', 'sics_csv'):
        malos = {c: v['puesto'] for c, v in t[prov]['codigos'].items() if v['puesto'] not in t['puestos']}
        if malos:
            raise ValueError(f'config/puestos.yaml · {prov}: puestos que no son del club: {malos}')
    return t


def minutos_por_puesto_wyscout(df: pd.DataFrame, claves: list[str]) -> pd.DataFrame:
    """Filas jugador × partido de Wyscout → minutos por puesto.

    `claves`: columnas que identifican al jugador y al periodo (p. ej. jugador y
    competición). Con varios códigos en un partido, los minutos se reparten a
    partes iguales entre los puestos distintos (config: multi_codigo).
    Devuelve también las filas sin puesto, con `puesto` nulo y el código en
    `codigo_desconocido`.
    """
    t = tabla()['wyscout']
    if t['multi_codigo'] != 'reparto_igual':
        raise ValueError(f'multi_codigo no soportado: {t["multi_codigo"]!r}')
    filas = []
    for _, r in df.iterrows():
        codigos = [c.strip() for c in str(r.posicion).split(',')] if pd.notna(r.posicion) else []
        desconocidos = [c for c in codigos if c not in t['codigos']]
        puestos = sorted({t['codigos'][c]['puesto'] for c in codigos if c in t['codigos']})
        base = {k: r[k] for k in claves}
        if desconocidos or not puestos:
            filas.append({**base, 'puesto': None, 'minutos': r.minutos,
                          'codigo_desconocido': ', '.join(desconocidos) or None})
            continue
        for p in puestos:
            filas.append({**base, 'puesto': p, 'minutos': r.minutos / len(puestos),
                          'codigo_desconocido': None})
    return pd.DataFrame(filas)


def puesto_sics_csv(df: pd.DataFrame) -> pd.Series:
    """Puesto por fila del CSV de SICS (un partido). Nulo si el código no está en la tabla."""
    t = tabla()['sics_csv']
    por_codigo = df.posicion.map(lambda c: t['codigos'].get(c, {}).get('puesto'))
    por_macro = df.macro.map(t['macro_si_vacio'])
    return por_codigo.where(df.posicion.notna(), por_macro)


def puesto_temporada(minutos: pd.DataFrame, claves: list[str]) -> pd.DataFrame:
    """Puesto de temporada = el de más minutos. Lleva la cuota de minutos de ese
    puesto sobre los minutos con puesto conocido, para ver si es un puesto claro."""
    m = minutos.dropna(subset=['puesto']).groupby(claves + ['puesto'], as_index=False).minutos.sum()
    tot = m.groupby(claves).minutos.transform('sum')
    m['cuota'] = m.minutos / tot
    m = m.sort_values(claves + ['minutos', 'puesto'], ascending=[True] * len(claves) + [False, True])
    return m.groupby(claves, as_index=False).first().rename(columns={'minutos': 'minutos_en_puesto'})


@cache
def formaciones() -> dict:
    with open(CONFIG / 'formaciones_sics.yaml', encoding='utf-8') as f:
        t = yaml.safe_load(f)
    validos = set(tabla()['puestos'])
    for sis, v in t['formaciones'].items():
        lineas = [int(x) for x in sis.split('-')]
        if len(v['casillas']) != 11 or sum(lineas) != 10:
            raise ValueError(f'config/formaciones_sics.yaml · {sis}: 11 casillas y 10 de campo')
        if set(v['casillas']) - validos:
            raise ValueError(f'config/formaciones_sics.yaml · {sis}: {set(v["casillas"]) - validos}')
    return t


def puesto_sics_json(alineaciones: pd.DataFrame, eventos: pd.DataFrame) -> pd.DataFrame:
    """Puesto por jugador en un partido, desde el sistema y la casilla del JSON.

    Titular: puesto de su casilla en el sistema de su equipo. Suplente: hereda la
    casilla del jugador al que reemplaza (pares Player Out → Player In en el mismo
    instante, emparejados por orden). Sistema desconocido o suplente sin pareja:
    sin puesto. Devuelve jugador_id, casilla, puesto y `origen_puesto`:
      casilla | heredado      asignado por la regla
      … + _dudoso             el macropuesto del JSON no es compatible con ese puesto
    """
    t = formaciones()
    a = alineaciones.set_index('jugador_id')
    casilla = a.module_position.where(a.estado == 'start').astype('Int64')
    origen = pd.Series(pd.NA, index=a.index, dtype='object')
    origen[casilla.notna()] = 'casilla'

    cambios = eventos[eventos.evento.isin(['Player Out', 'Player In'])].sort_values('orden')
    for (_, _, _), g in cambios.groupby(['equipo_id', 'periodo', 't_ini_s'], sort=False):
        salen = g[g.evento == 'Player Out'].jugador_id.tolist()
        entran = g[g.evento == 'Player In'].jugador_id.tolist()
        for s, e in zip(salen, entran):
            if s in casilla.index and e in casilla.index and pd.notna(casilla[s]):
                casilla[e], origen[e] = casilla[s], 'heredado'

    def puesto(j):
        sis = t['formaciones'].get(a.modulo[j])
        return sis['casillas'][int(casilla[j]) - 1] if sis is not None and pd.notna(casilla[j]) else None

    out = pd.DataFrame({'casilla': casilla, 'puesto': [puesto(j) for j in a.index]}, index=a.index)
    out['origen_puesto'] = origen.where(out.puesto.notna())
    dudoso = [p is not None and m not in t['compatibles'][p] for p, m in zip(out.puesto, a.posicion)]
    out.loc[dudoso, 'origen_puesto'] = out.loc[dudoso, 'origen_puesto'] + '_dudoso'
    return out.reset_index()
