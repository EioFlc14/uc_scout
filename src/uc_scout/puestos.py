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

