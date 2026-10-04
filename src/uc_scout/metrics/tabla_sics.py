"""Tabla jugador × partido de SICS con las columnas que usan los indicadores.

Origen de cada columna (§4.2, config/recetas_sics_json.yaml):
  · métrica derivada                 → del JSON (config/derivadas_sics.yaml);
  · receta `verificada`              → del JSON (trae a todos los jugadores);
  · receta coherente, sin receta, o
    métrica de modelo (xG, xT…)      → del CSV del mismo partido.

Si el jugador no está en el CSV (§4.5: el export trae 12 de 16) o no hay CSV,
las columnas que salen del CSV quedan NULAS: no se rellenan con 0. Un nulo en un
partido deja nula esa columna en la temporada (motor de scoring).

Puesto del partido, columna `origen_puesto`:
  · `csv`                        del CSV, si trae al jugador (config/puestos.yaml);
  · `casilla` / `heredado`       si no, del sistema y la casilla del JSON
                                 (config/formaciones_sics.yaml), que sirve para los
                                 dos equipos; `…_dudoso` si su macropuesto no encaja.
"""
from functools import cache

import pandas as pd
import yaml

from uc_scout import puestos
from uc_scout.ingest.sics_json import PartidoSICS
from uc_scout.metrics import derivadas
from uc_scout.metrics.minutos import minutos_jugados
from uc_scout.metrics.recetas import aplicar
from uc_scout.rutas import CONFIG


@cache
def recetas() -> dict:
    with open(CONFIG / 'recetas_sics_json.yaml', encoding='utf-8') as f:
        return yaml.safe_load(f)


def origen_columnas(columnas: set[str]) -> dict[str, str]:
    """columna → 'deriv' | 'json' | 'csv'."""
    r = recetas()['recetas']
    deriv = set(derivadas.nombres())
    return {c: 'deriv' if c in deriv else
               'json' if r.get(c, {}).get('estado') == 'verificada' else 'csv' for c in columnas}


def tabla_partido(p: PartidoSICS, csv: pd.DataFrame | None, columnas: set[str]) -> pd.DataFrame:
    origen = origen_columnas(columnas)
    del_json = {c: recetas()['recetas'][c] for c, o in origen.items() if o == 'json'}
    del_csv = [c for c, o in origen.items() if o == 'csv']

    m = minutos_jugados(p.eventos, p.alineaciones)
    m = m[m.minutos > 0].copy()
    m['nombre_sics'] = m.apellido + ' ' + m.nombre
    for k in ('competicion', 'temporada', 'fecha'):
        m[k] = p.partido[k]
    m['equipo'] = m.equipo_id.map(p.alineaciones.drop_duplicates('equipo_id').set_index('equipo_id').equipo)

    conteos = aplicar(p.eventos, del_json, clave='id').reindex(m.jugador_id).fillna(0)
    t = m.set_index('jugador_id').join(conteos)
    for c in del_json:
        t[c] = t[c].fillna(0) if c in t else 0
    del_deriv = [c for c, o in origen.items() if o == 'deriv']
    if del_deriv:
        d = derivadas.calcular(p.eventos)[del_deriv]
        t = t.join(d.reindex(t.index).fillna(0))

    pj = puestos.puesto_sics_json(p.alineaciones, p.eventos).set_index('jugador_id')
    t['puesto_json'] = pj.puesto.reindex(t.index)
    t['origen_puesto'] = pj.origen_puesto.reindex(t.index)
    if csv is not None:
        c = csv.set_index('jugador')
        t['puesto_csv'] = t.nombre_sics.map(puestos.puesto_sics_csv(csv).set_axis(csv.jugador))
        for col in del_csv:
            t[col] = t.nombre_sics.map(c[col]) if col in c else pd.NA
    else:
        t['puesto_csv'] = None
        for col in del_csv:
            t[col] = pd.NA
    t['puesto'] = t.puesto_csv.where(t.puesto_csv.notna(), t.puesto_json)
    t.loc[t.puesto_csv.notna(), 'origen_puesto'] = 'csv'
    return t.reset_index()
