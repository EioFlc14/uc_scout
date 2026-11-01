"""
Hoja para que el club valide la traducción de posiciones → puestos del club
(config/puestos.yaml, CLAUDE.md §3.1), con jugadores de la Serie A que conoce.

    uv run python analysis/gen_validacion_posiciones.py
    → analysis/Validacion_posiciones.xlsx

Para cada código marcado `a_validar` dice qué es, a qué puesto va hoy, cuál es la
alternativa, cuántos jugadores hay y cuáles de la Serie A 2026 juegan ahí, con la
columna "Decisión del club" vacía. Cambiar una traducción es editar una línea de
config/puestos.yaml y volver a correr el pipeline.

Wyscout: la 1.ª posición del export de liga entera (la principal, §3.1), sobre las
siete ligas del alcance. SICS: la posición detallada del CSV de temporada de la
Serie A 2026.
"""
import sys
from pathlib import Path

import openpyxl
import pandas as pd
import yaml
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'src'))

from uc_scout.ingest import obtener  # noqa: E402
from uc_scout.ingest.sics_csv import parsear_temporada  # noqa: E402
from uc_scout.ingest.wyscout_liga import combinar, parsear  # noqa: E402
from uc_scout.rutas import CONFIG, DATA  # noqa: E402

OUT = RAIZ / 'analysis' / 'Validacion_posiciones.xlsx'
SERIE_A = {'wyscout': 'Ecuador. Liga Pro'}
CSV_SICS = DATA / 'raw' / 'sics' / 'sics_temporada_LIGAPRO-SERIE-A_2026_completa.csv'
EJEMPLOS = 8

# Qué es cada código, en palabras del club (los de Wyscout no vienen explicados).
QUE_ES = {
    'GK': 'arquero', 'CB': 'central', 'LCB': 'central izquierdo', 'RCB': 'central derecho',
    'LCB3': 'central izquierdo de una línea de 3', 'RCB3': 'central derecho de una línea de 3',
    'LB': 'lateral izquierdo', 'RB': 'lateral derecho',
    'LB5': 'lateral izquierdo de una línea de 5', 'RB5': 'lateral derecho de una línea de 5',
    'LWB': 'carrilero izquierdo', 'RWB': 'carrilero derecho',
    'DMF': 'pivote único', 'LDMF': 'doble pivote, izquierdo', 'RDMF': 'doble pivote, derecho',
    'LCMF3': 'interior izquierdo de un medio de 3', 'RCMF3': 'interior derecho de un medio de 3',
    'LCMF': 'medio centro izquierdo de un medio de dos', 'RCMF': 'medio centro derecho de un medio de dos',
    'AMF': 'mediapunta central', 'LAMF': 'mediapunta abierto por izquierda',
    'RAMF': 'mediapunta abierto por derecha', 'LW': 'extremo izquierdo', 'RW': 'extremo derecho',
    'LWF': 'extremo izquierdo adelantado', 'RWF': 'extremo derecho adelantado',
    'CF': 'delantero centro', 'SS': 'segundo delantero',
}

# La otra opción razonable para cada código a validar.
ALTERNATIVA = {
    'LB5': 'Central (si la línea de 5 lo usa de tercer central)', 'RB5': 'Central (si la línea de 5 lo usa de tercer central)',
    'LWB': 'Extremo', 'RWB': 'Extremo', 'LDMF': '2 altura', 'RDMF': '2 altura',
    'LCMF': 'Mediocentro', 'RCMF': 'Mediocentro', 'LAMF': '3 altura', 'RAMF': '3 altura', 'SS': '3 altura',
    'Defensive Midfielder': '2 altura no es posible: SICS no separa al interior del pivote',
    'Attacking Midfielder': '2 altura', 'Left Full Back': 'Extremo (si es carrilero)',
    'Right Full Back': 'Extremo (si es carrilero)', 'Left Midfielder': '2 altura', 'Right Midfielder': '2 altura',
}

CAB = Font(bold=True, color='FFFFFF')
FONDO = PatternFill('solid', fgColor='1F3864')
GRIS = Font(color='808080', italic=True)


def jugadores_wyscout() -> pd.DataFrame:
    partes = [parsear(obtener('wyscout_liga', str(f)))
              for f in sorted((DATA / 'raw' / 'wyscout_liga').glob('*.xlsx'))]
    wl, _ = combinar(partes)
    wl = wl[wl.minutos > 0]
    return pd.DataFrame({'codigo': wl.posicion, 'nombre': wl.jugador_wyscout, 'equipo': wl.equipo,
                         'minutos': wl.minutos, 'serie_a': wl.liga == SERIE_A['wyscout']})


def jugadores_sics() -> pd.DataFrame:
    t = parsear_temporada(obtener('sics_csv', str(CSV_SICS)))
    t = t[t.minutos > 0]
    return pd.DataFrame({'codigo': t.posicion, 'nombre': t.jugador, 'equipo': t.equipo,
                         'minutos': t.minutos, 'serie_a': True})


def filas(proveedor: str, codigos: dict, j: pd.DataFrame) -> list[dict]:
    out = []
    for cod, v in codigos.items():
        g = j[j.codigo == cod]
        sa = g[g.serie_a].sort_values('minutos', ascending=False)
        ej = '; '.join(f'{n} ({e}, {int(m)}′)' for n, e, m in sa[['nombre', 'equipo', 'minutos']].head(EJEMPLOS)
                       .itertuples(index=False))
        out.append({
            'Proveedor': proveedor, 'Código': cod,
            'Qué es': QUE_ES.get(cod, v.get('nota', '')) if proveedor == 'Wyscout' else (v.get('nota') or ''),
            'Puesto del club hoy': v['puesto'],
            'Alternativa': ALTERNATIVA.get(cod, ''),
            'A validar': 'sí' if v.get('a_validar') else 'no',
            'Jugadores (todas las ligas)' if proveedor == 'Wyscout' else 'Jugadores (Serie A)': len(g),
            'Jugadores en la Serie A': len(sa),
            'Ejemplos en la Serie A 2026 (más minutos primero)': ej,
            'Decisión del club': '',
        })
    return out


def construir() -> dict[str, pd.DataFrame]:
    t = yaml.safe_load(open(CONFIG / 'puestos.yaml', encoding='utf-8'))
    df = pd.DataFrame(filas('Wyscout', t['wyscout']['codigos'], jugadores_wyscout())
                      + filas('SICS', t['sics_csv']['codigos'], jugadores_sics()))
    df = df[(df['Jugadores en la Serie A'] > 0) | (df['A validar'] == 'sí')]
    return {'Para decidir': df[df['A validar'] == 'sí'].drop(columns='A validar'),
            'Todas las posiciones': df}


LEEME = [
    ('Qué es', 'Cada proveedor describe la posición del jugador con sus propios códigos, y el sistema los '
               'traduce a los 8 puestos del club. El puesto decide contra quién se compara al jugador y qué '
               'criterios se le aplican. Algunas traducciones no son obvias y las tiene que decidir el club.'),
    ('Qué se pide', 'En la hoja "Para decidir", mirar los ejemplos de cada posición y escribir en "Decisión '
                    'del club" a qué puesto debe ir: el de hoy o la alternativa (u otro).'),
    ('Ejemplos', 'Jugadores de la Serie A 2026 con esa posición como principal, ordenados por minutos. En '
                 'Wyscout, la principal es la primera del export de liga (coincide con la de más minutos en '
                 'el 93 % de los casos). En SICS, la posición detallada de su CSV de temporada.'),
    ('SICS y el 2 altura', 'SICS no distingue al interior del pivote: los dos llegan como "Defensive '
                           'Midfielder". Por eso en SICS no hay 2 altura, y hoy todos van a Mediocentro.'),
    ('Después', 'Cada decisión es una línea de config/puestos.yaml. Se cambia, se vuelve a correr el '
                'pipeline y el ranking se rehace con los grupos nuevos.'),
]


def escribir(hojas: dict[str, pd.DataFrame]) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Léeme'
    ws.append(['Posiciones de cada proveedor → puestos del club'])
    ws['A1'].font = Font(bold=True, size=14)
    ws.append(['Generado por analysis/gen_validacion_posiciones.py desde config/puestos.yaml'])
    ws['A2'].font = GRIS
    ws.append([])
    for k, v in LEEME:
        ws.append([k, v])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        ws.cell(ws.max_row, 2).alignment = Alignment(wrap_text=True, vertical='top')
    ws.column_dimensions['A'].width = 22
    ws.column_dimensions['B'].width = 110
    for nombre, df in hojas.items():
        ws = wb.create_sheet(nombre)
        ws.append(list(df.columns))
        for c in ws[1]:
            c.font, c.fill = CAB, FONDO
            c.alignment = Alignment(wrap_text=True, vertical='top')
        for fila in df.itertuples(index=False):
            ws.append([None if pd.isna(v) else v for v in fila])
        for i, col in enumerate(df.columns, 1):
            ancho = 80 if col.startswith('Ejemplos') else min(max(10, max(len(str(v)) for v in
                                                                     [col, *df[col]]) + 2), 40)
            ws.column_dimensions[get_column_letter(i)].width = ancho
            for celda in ws[get_column_letter(i)][1:]:
                celda.alignment = Alignment(wrap_text=True, vertical='top')
        ws.freeze_panes = 'C2'
    wb.save(OUT)


def main():
    hojas = construir()
    escribir(hojas)
    d = hojas['Para decidir']
    print(f'{OUT.relative_to(RAIZ)}: {len(d)} posiciones para decidir '
          f'({(d.Proveedor == "Wyscout").sum()} Wyscout, {(d.Proveedor == "SICS").sum()} SICS)')


if __name__ == '__main__':
    main()
