"""Export de liga entera de Wyscout → tabla de temporada (§7.2 punto 23).

Una fila por jugador × liga × temporada, con las columnas del export por jugador
reconstruidas como totales de temporada (config/export_wyscout_liga.yaml):
`total`, `por90` (× minutos / 90) o `pct` (× el total de su base). Las columnas que
la plantilla del export no trae quedan nulas: el criterio que las usa sale sin dato
en todo el grupo y su peso se reparte (§5.18).

No trae competición ni temporada: salen del nombre de archivo,
    wyscout_liga_<LIGA>_<temporada>_<corte>.xlsx
con <LIGA> una clave de `ligas` en el YAML, que da la competición con la grafía del
export por jugador (para que los dos formatos caigan en el mismo grupo).

Identidad: el export no trae id. La clave es `<equipo>/<jugador>`, con el equipo del
período exportado; dos filas con el mismo nombre en el mismo equipo llevan " (2)".
"""
import pandas as pd
import yaml

from uc_scout.rutas import CONFIG

ID = 'liga:'      # prefijo del jugador_id: no se confunde con el de una carpeta de plantel


def config() -> dict:
    with open(CONFIG / 'export_wyscout_liga.yaml', encoding='utf-8') as f:
        return yaml.safe_load(f)


def meta(archivo: str) -> dict:
    partes = archivo.rsplit('.', 1)[0].split('_')
    ligas = config()['ligas']
    if len(partes) < 4 or partes[:2] != ['wyscout', 'liga'] or partes[2] not in ligas:
        raise ValueError(f'{archivo!r}: se espera wyscout_liga_<LIGA>_<temporada>_<corte>.xlsx '
                         f'con <LIGA> en {sorted(ligas)} (§8)')
    return {'liga': ligas[partes[2]], 'temporada': partes[3], 'corte': partes[4] if len(partes) > 4 else None}


def parsear(crudo: dict) -> pd.DataFrame:
    cfg = config()
    m = meta(crudo['archivo'])
    enc, *datos = crudo['filas']
    # El export repite encabezados ("Duelos aéreos en los 90", "Asistencias/90"): manda
    # la primera aparición, que es la verificada; las siguientes llevan ".1", ".2"…
    nombres, vistos = [], {}
    for c in enc:
        c = str(c).strip() if c is not None else ''
        nombres.append(f'{c}.{vistos[c]}' if c in vistos else c)
        vistos[c] = vistos.get(c, 0) + 1
    df = pd.DataFrame(datos, columns=nombres).dropna(how='all')
    ide = cfg['identificacion']
    fuentes = [v for regla in cfg['columnas'].values() for k, v in regla.items() if k != 'de']
    faltan = [c for c in [*ide.values(), *fuentes] if c not in df]
    if faltan:
        raise ValueError(f"{crudo['archivo']}: faltan columnas del export de liga: {faltan}")
    minutos = pd.to_numeric(df[ide['minutos']], errors='coerce')
    out = pd.DataFrame({
        'jugador_wyscout': df[ide['jugador']].astype(str).str.strip(),
        'equipo': df[ide['equipo']].astype(str).str.strip(),
        # En el export de liga la 1.ª posición es la principal de la temporada:
        # coincide con el puesto de más minutos en 93 % de 331 jugadores de Serie A
        # (frente al 82 % repartiendo entre todas; verificado el 2026-10-31).
        'posicion': df[ide['posicion']].where(df[ide['posicion']].notna()).str.split(',').str[0].str.strip(),
        'posiciones': df[ide['posicion']].where(df[ide['posicion']].notna()),
        'minutos': minutos,
        'partidos': pd.to_numeric(df[ide['partidos']], errors='coerce'),
    })
    base = out.equipo + '/' + out.jugador_wyscout
    n = base.groupby(base).cumcount()
    out.insert(0, 'jugador_id', ID + base + n.map(lambda i: f' ({i + 1})' if i else ''))
    for col, regla in cfg['columnas'].items():       # en orden: un `pct` usa una base ya hecha
        if 'total' in regla:
            v = pd.to_numeric(df[regla['total']], errors='coerce')
        elif 'por90' in regla:
            v = pd.to_numeric(df[regla['por90']], errors='coerce') * minutos / 90
        else:
            v = pd.to_numeric(df[regla['pct']], errors='coerce') / 100 * out[regla['de']]
        out[col] = v.to_numpy()
    for col in cfg['no_disponibles']:
        out[col] = float('nan')
    for k, c in cfg['mercado'].items():
        out[k] = df[c].to_numpy() if c in df else None
    return out.assign(liga=m['liga'], temporada=m['temporada'], corte=m['corte'],
                      archivo=crudo['archivo']).reset_index(drop=True)


def _ids(df: pd.DataFrame) -> pd.Series:
    base = df.equipo + '/' + df.jugador_wyscout
    n = base.groupby([df.liga, df.temporada, base]).cumcount()
    return ID + base + n.map(lambda i: f' ({i + 1})' if i else '')


def pertenencia(wl: pd.DataFrame, cfg: dict | None = None) -> pd.Series:
    """Liga actual (competición) de cada fila, o None si su equipo no es de ninguna
    liga cubierta. Regla en `pertenencia` de config/export_wyscout_liga.yaml."""
    cfg = cfg or config()
    p = cfg['pertenencia']
    club = wl.equipo.str.replace(p['filial'], '', regex=True)
    t = wl.groupby([wl.temporada, wl.liga, club]).agg(filas=('minutos', 'size'), minutos=('minutos', 'sum'))
    t.index.names = ['temporada', 'liga', 'club']
    miembro = {}
    for (temp, liga), g in t.groupby(level=['temporada', 'liga']):
        completos = g[g.filas >= 10]
        clubes = g.index.get_level_values('club')
        if len(completos) < p['min_equipos']:
            sel = clubes                                  # export parcial: no se infiere
        else:
            sel = clubes[(g.minutos >= p['minimo'] * completos.minutos.median()).to_numpy()]
        for c in sel:
            miembro.setdefault((temp, c), set()).add(liga)
    ligas = config()['ligas']
    manual = {k: (ligas[v] if v else None) for k, v in (p.get('manual') or {}).items()}

    def actual(temp, liga, c):
        if c in manual:
            return manual[c]
        m = miembro.get((temp, c), set())
        if liga in m:
            return liga
        return next(iter(m)) if len(m) == 1 else None    # ninguna, o ambigua: fuera
    return pd.Series([actual(*k) for k in zip(wl.temporada, wl.liga, club)], index=wl.index)


def combinar(partes: list[pd.DataFrame], con_sin_metricas: bool = False):
    """Junta los archivos de liga (una liga puede venir en trozos por edad, que se
    pisan en la edad del corte), quita las filas repetidas, rehace los ids y deja
    solo los jugadores cuyo equipo es de una liga cubierta (`pertenencia`).

    Con `con_sin_metricas`, devuelve además las filas de la liga que Wyscout dejó
    sin métricas (menos de 400'): no se puntúan, pero traen edad, valor y contrato."""
    wl = pd.concat(partes, ignore_index=True)
    datos = [c for c in wl.columns if c not in ('jugador_id', 'archivo')]
    wl = wl.drop_duplicates(subset=datos).reset_index(drop=True)
    wl['jugador_id'] = _ids(wl)
    wl['liga_actual'] = pertenencia(wl)
    fuera = wl.liga_actual.isna()
    # El export puede llevar un mínimo de minutos para las métricas (los de Diego,
    # 400'): por debajo, Wyscout deja vacías TODAS las columnas. Sin una sola métrica
    # no hay nada que puntuar; con todo en 0 hundirían su grupo.
    metricas = [c for c, r in config()['columnas'].items() if 'por90' in r and c in wl]
    vacio = ~fuera & wl[metricas].isna().all(axis=1) & (wl.minutos > 0)
    info = {'repetidas': int(sum(len(p) for p in partes) - len(wl)),
            'excluidos_fuera_de_cobertura': wl[fuera].groupby('liga').size().to_dict(),
            'de_otra_liga_actual': wl[~fuera & (wl.liga_actual != wl.liga)].groupby('liga').size().to_dict(),
            'sin_metricas': {l: {'jugadores': int(len(g)), 'minutos_max': int(g.minutos.max())}
                             for l, g in wl[vacio].groupby('liga')}}
    out = wl[~fuera & ~vacio].reset_index(drop=True)
    if con_sin_metricas:
        return out, info, wl[vacio].reset_index(drop=True)
    return out, info
