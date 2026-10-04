"""Ajuste por liga y por equipo (§5.4, §5.7): el score de un perfil llevado a la
escala de la liga de referencia, para comparar jugadores de ligas distintas.

    score ajustado = score × factor de su liga × factor de su equipo

Factores en config/pesos_contexto.yaml, que rellena el club. Se aplica al
consultar, sobre los scores ya calculados: cambiar un factor no reprocesa nada.
Liga sin factor → sin ajustado (nunca se supone 1). Equipo sin factor → 1.
"""
from functools import cache

import pandas as pd
import yaml

from uc_scout.maestra import plegar
from uc_scout.rutas import CONFIG


@cache
def config() -> dict:
    with open(CONFIG / 'pesos_contexto.yaml', encoding='utf-8') as f:
        return yaml.safe_load(f)


def _indice(seccion: dict, proveedor: str) -> dict[str, tuple[str, float | None]]:
    """nombre del proveedor (plegado) → (nombre del club, factor)."""
    out = {}
    for nombre, v in (seccion or {}).items():
        for alias in (v.get('alias') or {}).get(proveedor) or []:
            out[plegar(alias)] = (nombre, v.get('factor'))
    return out


def ajustar(perfiles: pd.DataFrame, proveedor: str, equipos: pd.Series | None = None,
            cfg: dict | None = None) -> pd.DataFrame:
    """Añade liga_club, factor_liga, equipo_club, factor_equipo y puntos_ajustados.

    `equipos`: jugador → equipo, si se conoce (SICS lo tiene; Wyscout no).
    """
    cfg = config() if cfg is None else cfg
    ligas, eqs = _indice(cfg.get('ligas'), proveedor), _indice(cfg.get('equipos'), proveedor)
    r = perfiles.copy()
    liga = r.liga.map(lambda x: ligas.get(plegar(str(x)), (None, None)))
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
