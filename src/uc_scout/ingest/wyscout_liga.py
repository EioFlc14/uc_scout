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
        'posicion': df[ide['posicion']].where(df[ide['posicion']].notna()),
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
