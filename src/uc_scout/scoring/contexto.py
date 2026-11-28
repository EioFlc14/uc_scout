"""Ajuste por liga y por equipo (§5.4, §5.7): el score de un perfil llevado a la
escala de la liga de referencia, para comparar jugadores de ligas distintas.

    score ajustado = score × factor de su liga × factor de su equipo

Factores en config/pesos_contexto.yaml, que rellena el club. Se aplica al
consultar, sobre los scores ya calculados: cambiar un factor no reprocesa nada.
Liga sin factor → sin ajustado (nunca se supone 1). Equipo sin factor → 1.

Un solo factor por liga, el mismo para todos los puestos y criterios (decidido el
2026-10-08): `factor` es un número > 0 o null, nunca un desglose. `validar` lo
exige al leer el archivo.
"""
from functools import cache

import pandas as pd
import yaml

from uc_scout.maestra import plegar
from uc_scout.rutas import CONFIG


def lectura_ajustado(cfg: dict | None = None) -> str:
    """Cómo se lee el score ajustado, con el nombre de la liga de referencia."""
    cfg = config() if cfg is None else cfg
    return f"Qué nivel tendría este jugador si jugara en {cfg['referencia']}"


def validar(cfg: dict) -> dict:
    """Falla con un mensaje claro si algún factor no es un número > 0 o null.

    Un factor por liga (y opcionalmente por equipo), igual para todos los puestos:
    un desglose por puesto, un texto o un factor ≤ 0 no se aceptan.
    """
    errores = []
    for seccion in ('ligas', 'equipos'):
        for nombre, v in (cfg.get(seccion) or {}).items():
            f = (v or {}).get('factor')
            if f is None:
                continue
            if isinstance(f, bool) or not isinstance(f, (int, float)):
                errores.append(f'{seccion} · {nombre}: el factor debe ser un solo número '
                               f'(igual para todos los puestos) o vacío, no {f!r}')
            elif f <= 0:
                errores.append(f'{seccion} · {nombre}: el factor debe ser mayor que 0, no {f}')
    ref = cfg.get('referencia')
    if ref is not None and ((cfg.get('ligas') or {}).get(ref) or {}).get('factor') != 1:
        errores.append(f'la liga de referencia ({ref}) debe tener factor 1')
    if errores:
        raise ValueError('config/pesos_contexto.yaml:\n  ' + '\n  '.join(errores))
    return cfg


@cache
def config() -> dict:
    with open(CONFIG / 'pesos_contexto.yaml', encoding='utf-8') as f:
        return validar(yaml.safe_load(f))


def _indice(seccion: dict, proveedor: str) -> dict[str, tuple[str, float | None]]:
    """nombre del proveedor (plegado) → (nombre del club, factor)."""
    out = {}
    for nombre, v in (seccion or {}).items():
        for alias in (v.get('alias') or {}).get(proveedor) or []:
            out[plegar(alias)] = (nombre, v.get('factor'))
    return out


def en_alcance(ligas: pd.Series, proveedor: str, cfg: dict | None = None) -> pd.Series:
    """True para las ligas que entran al sistema.

    Con `solo_ligas_con_factor: true` en pesos_contexto.yaml (decisión del autor,
    2026-11-28), solo entran las ligas a las que el club les dio peso; el resto de
    lo descargado no se puntúa. Sin esa clave, entran todas."""
    cfg = config() if cfg is None else cfg
    if not cfg.get('solo_ligas_con_factor'):
        return pd.Series(True, index=ligas.index)
    idx = _indice(cfg.get('ligas'), proveedor)
    ok = {k for k, (_, f) in idx.items() if f is not None}
    return ligas.astype(str).map(lambda l: plegar(l) in ok)


def ajustar(perfiles: pd.DataFrame, proveedor: str, equipos: pd.Series | None = None,
            cfg: dict | None = None, ligas_actuales: pd.Series | None = None) -> pd.DataFrame:
    """Añade liga_club, factor_liga, equipo_club, factor_equipo y puntos_ajustados.

    `equipos`: jugador → equipo, si se conoce (SICS lo tiene; Wyscout no).
    `ligas_actuales`: jugador → liga en la que juega su equipo AHORA, si difiere de
    la liga del score (export de liga de Wyscout de 12 meses: ascendidos y
    descendidos, decidido el 2026-10-31). El factor es el de la liga actual.
    """
    cfg = config() if cfg is None else validar(cfg)
    ligas, eqs = _indice(cfg.get('ligas'), proveedor), _indice(cfg.get('equipos'), proveedor)
    r = perfiles.copy()
    liga_factor = r.liga
    if ligas_actuales is not None:
        liga_factor = r.jugador.map(ligas_actuales).where(lambda s: s.notna(), r.liga)
    liga = liga_factor.map(lambda x: ligas.get(plegar(str(x)), (None, None)))
    r['liga_club'] = [l for l, _ in liga]
    r['factor_liga'] = pd.to_numeric(pd.Series([f for _, f in liga], index=r.index), errors='coerce')
    if equipos is not None:
        eq = r.jugador.map(equipos).map(lambda x: eqs.get(plegar(str(x)), (None, None)) if pd.notna(x) else (None, None))
    else:
        eq = pd.Series([(None, None)] * len(r), index=r.index)
    r['equipo_club'] = [e for e, _ in eq]
    r['factor_equipo'] = pd.to_numeric(pd.Series([f for _, f in eq], index=r.index), errors='coerce')
    r['puntos_ajustados'] = r.puntos * r.factor_liga * r.factor_equipo.fillna(1.0)
    return r


def ligas_sin_factor(perfiles: pd.DataFrame, proveedor: str, cfg: dict | None = None) -> list[str]:
    """Ligas de los datos que no pueden entrar en la comparación, con el motivo."""
    cfg = config() if cfg is None else cfg
    ligas = _indice(cfg.get('ligas'), proveedor)
    out = []
    for l in sorted(perfiles.liga.unique()):
        nombre, f = ligas.get(plegar(str(l)), (None, None))
        if nombre is None:
            out.append(f'{l} (sin alias en config/pesos_contexto.yaml)')
        elif f is None:
            out.append(f'{l} → {nombre} (factor pendiente)')
    return out
