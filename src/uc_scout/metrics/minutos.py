"""Minutos jugados por jugador y partido, desde el eventing de SICS.

Hacen falta para todo lo que se normaliza por 90 (§8 Convenciones) y para el
umbral de evaluabilidad (§5.12). Se calculan solo con el JSON:

  · entra: 0 si es titular (`estado == 'start'`), o el `Player In`;
  · sale:  el primero entre `Player Out` y `Red Card`, o el final del partido;
  · final del partido = fin del último evento (misma aproximación que el parser,
    que no conoce el pitido final).

Incluye el añadido, igual que el `Play Time` del CSV (§4.5). Un suplente que no
entra juega 0.
"""
import pandas as pd


def minutos_jugados(eventos: pd.DataFrame, alineaciones: pd.DataFrame) -> pd.DataFrame:
    fin_partido = int(eventos.t_fin_s.max())

    def primero(evento: str) -> pd.Series:
        return eventos[eventos.evento == evento].groupby('jugador_id').t_ini_s.min()

    entra, sale, roja = primero('Player In'), primero('Player Out'), primero('Red Card')

    m = alineaciones[['partido_id', 'equipo_id', 'jugador_id', 'apellido', 'nombre', 'estado', 'posicion']].copy()
    m['t_entra_s'] = m.jugador_id.map(entra)
    m.loc[m.estado == 'start', 't_entra_s'] = 0
    jugo = m.t_entra_s.notna()

    t_sale = pd.concat([m.jugador_id.map(sale), m.jugador_id.map(roja)], axis=1)
    m['t_sale_s'] = t_sale.min(axis=1).where(jugo)
    m.loc[jugo & m.t_sale_s.isna(), 't_sale_s'] = fin_partido
    m['motivo_salida'] = None
    m.loc[jugo, 'motivo_salida'] = 'final'
    m.loc[jugo & m.jugador_id.map(sale).eq(m.t_sale_s), 'motivo_salida'] = 'cambio'
    m.loc[jugo & m.jugador_id.map(roja).eq(m.t_sale_s), 'motivo_salida'] = 'roja'

    m['minutos'] = ((m.t_sale_s - m.t_entra_s) / 60).fillna(0.0)
    for c in ('t_entra_s', 't_sale_s'):
        m[c] = m[c].astype('Int64')
    return m
