"""Aplica recetas JSON → columnas con nombre del CSV de SICS (config/recetas_sics_json.yaml).

Una receta filtra eventos del JSON y los cuenta por jugador:
  evento     uno o varios tipos (se suman)
  tags       todos deben estar presentes
  sin_tags   ninguno puede estar presente
  resultado  POS / NEG (clave `result` del JSON)
  rol        jugador (autor, por defecto) | receptor
  zona       nombre de ZONAS; coordenadas Norm (§4.1)
  espejo     true → cuenta SOLO eventos "… Against". Van con el equipo que defiende
             y, en `Shot Against`, con su arquero (§4.1): sirven para métricas del
             defensor. Por defecto los espejos nunca cuentan como acción propia.
"""
import pandas as pd

# Cancha 105 × 68 (§4.1). Área: 16,5 m de fondo y 40,32 m de ancho. Umbrales
# verificados al reproducir el CSV (analysis/gen_recetas.py).
ZONAS = {
    'inicio_campo_propio': {'x_ini': [None, 52.5]},
    'inicio_campo_rival':  {'x_ini': [52.5, None]},
    'fin_en_area_rival':   {'x_fin': [88.5, None], 'y_fin': [13.84, 54.16]},
}


def _en_zona(ev: pd.DataFrame, zona: str) -> pd.Series:
    m = pd.Series(True, index=ev.index)
    for col, (lo, hi) in ZONAS[zona].items():   # [lo, hi): inferior incluido, superior no
        if lo is not None:
            m &= ev[col] >= lo
        if hi is not None:
            m &= ev[col] < hi
    return m


def filtrar(ev: pd.DataFrame, r: dict) -> pd.DataFrame:
    tipos = r['evento'] if isinstance(r['evento'], list) else [r['evento']]
    m = ev.evento.isin(tipos) & (ev.es_espejo == bool(r.get('espejo')))
    for t in r.get('tags') or []:
        m &= ev.tags.map(lambda s, t=t: t in s)
    for t in r.get('sin_tags') or []:
        m &= ev.tags.map(lambda s, t=t: t not in s)
    if r.get('resultado'):
        m &= ev.resultado == r['resultado']
    if r.get('zona'):
        m &= _en_zona(ev, r['zona'])
    return ev[m]


def aplicar(ev: pd.DataFrame, recetas: dict, clave: str = 'nombre') -> pd.DataFrame:
    """Conteo por jugador de cada receta. `clave`: 'nombre' (apellido nombre, como
    el CSV) o 'id' (jugador_id / receptor_id)."""
    cols = {}
    for col, r in recetas.items():
        rol = r.get('rol', 'jugador')
        k = rol if clave == 'nombre' else f'{rol}_id'
        cols[col] = filtrar(ev, r).groupby(k).size()
    return pd.DataFrame(cols).fillna(0).astype(int)
