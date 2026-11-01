"""
Agenda para la reunión con el club: los temas a tratar, lo que se pide decidir y
el material de cada uno, con columnas vacías para anotar la respuesta.

    uv run python analysis/gen_agenda_club.py
    → analysis/Agenda_reunion_club.xlsx

Los factores de liga, los pesos y los indicadores de estilo salen de config/, así
que la agenda se rehace sola si cambian. Los textos de cada tema están aquí.

Hojas:
  Agenda              los temas en orden, con lo que se pide y el material
  Factores de liga    la propuesta provisional y una columna para el club
  Criterios a revisar los que quedaron débiles o son propuesta nuestra
  Estilo              indicadores que no puntúan hasta que el club diga el sentido
  Avisos              lo que conviene que sepan, sin decisión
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

from uc_scout.rutas import CONFIG  # noqa: E402

OUT = RAIZ / 'analysis' / 'Agenda_reunion_club.xlsx'
ALCANCE = ['Ecuador Serie A', 'Colombia Primera', 'Uruguay Primera', 'Argentina Primera Nacional',
           'Venezuela Primera', 'Ecuador Serie B', 'Panama LPF']
PROVEEDOR = {'sics': 'SICS', 'wyscout': 'Wyscout'}

CAB = Font(bold=True, color='FFFFFF')
FONDO = PatternFill('solid', fgColor='1F3864')
GRIS = Font(color='808080', italic=True)


def _yaml(nombre: str) -> dict:
    with open(CONFIG / nombre, encoding='utf-8') as f:
        return yaml.safe_load(f)


def pesos(cid: str) -> str:
    """'Extremo de juego 16 % · Extremo profundo 10 %' para un criterio."""
    per = _yaml('perfiles.yaml')['perfiles']
    return ' · '.join(f'{p["nombre"]} {p["pesos"][cid]:.0%}' for p in per.values() if cid in p['pesos'])


def nombre(cid: str) -> str:
    for b in _yaml('criterios.yaml')['puestos'].values():
        for c in b['criterios']:
            if c['id'] == cid:
                return c['nombre']
    return cid


AGENDA = [
    ('1', 'Factores de liga',
     'Un número por liga: "un jugador promedio de esa liga, ¿qué nivel tendría en la Serie A?" '
     '(Serie A = 1). Opcional: un factor por equipo.',
     'Deciden quién sale arriba en el ranking de mercado entre ligas. Con la propuesta actual Colombia '
     'vale lo mismo que la Serie A y domina el ranking.',
     'Hoja "Factores de liga" · config/pesos_contexto.yaml'),
    ('2', 'Validar las posiciones',
     'Para cada posición dudosa, a qué puesto del club va: doble pivote (¿Mediocentro o 2 altura?), '
     'carrileros (¿Lateral o Extremo?), mediapunta abierto (¿Extremo o 3 altura?), medio centro de un '
     'medio de dos (¿2 altura o Mediocentro?).',
     'El puesto decide contra quién se compara a cada jugador y qué criterios se le aplican.',
     'Validacion_posiciones.xlsx (17 posiciones con ejemplos de la Serie A)'),
    ('3', 'Cómo se mide cada criterio',
     '"Con los datos que tenemos, esto es lo que se puede medir y así lo medimos." Revisar los criterios '
     'que quedaron débiles o que son propuesta nuestra, y decir si alguna métrica debe cambiar de '
     'criterio o salir.',
     'Es la traducción de lo que el club quiere a números. Si no la reconocen como suya, el ranking no '
     'ordena por lo que buscan.',
     'Medicion_actual_por_proveedor.xlsx · hoja "Criterios a revisar"'),
    ('4', 'Indicadores de estilo',
     'Decir, en cada uno, si más es mejor, peor, o depende: saques cortos o largos del arquero, fueras de '
     'juego del delantero, faltas del central y del delantero, ritmo del mediocentro.',
     'Hoy se calculan y se muestran, pero no puntúan.',
     'Hoja "Estilo"'),
    ('5', 'Lo que no se puede medir',
     'Que sepan qué parte de cada perfil queda sin dato y que su peso se reparte entre lo medible. '
     'Ofrecer repesar centrales, laterales y extremos con el mapa de cobertura delante, si quieren.',
     '"Extremo profundo" se ofrece, pero se mide al 33-45 % y ordena casi como "Extremo de juego".',
     'Perfiles_y_cobertura.xlsx · Medicion_actual_por_proveedor.xlsx'),
    ('6', 'Primera revisión con el plantel',
     'Mirar dos o tres jugadores que conozcan bien (p. ej. F. Martínez, 1.º entre los mediocentros con '
     'Wyscout) y preguntar si los criterios altos y bajos coinciden con lo que ven.',
     'Si no coincide con lo que ven en sus propios jugadores, se corrige antes de usarlo en el mercado. '
     'Es el inicio de las revisiones continuas, no una sesión cerrada.',
     'Informe_plantel_Cato.xlsx (hoja "Para la sesión")'),
    ('7', 'Primer vistazo al mercado',
     'Ver el top por puesto de las siete ligas y decir qué filtros quieren por defecto (edad máxima, '
     'minutos mínimos, valor máximo, pie).',
     'Su reacción ante nombres concretos también valida el sistema.',
     'Dashboard (uv run streamlit run src/uc_scout/app/app.py)'),
]

CRITERIOS = [
    ('DM_002', 'Wyscout: queda solo con interceptaciones; el export de liga no trae recuperaciones ni duelos '
               'tras pérdida, que son lo que el criterio busca. SICS: sin dato (necesita el JSON).',
     '¿Se acepta medirlo así, o se deja sin dato en Wyscout?'),
    ('CB_001', 'Wyscout: con los mismos 4 indicadores que CB_004 (duelos defensivos, su %, entradas, '
               'interceptaciones): en el central dan el mismo número. SICS: sin dato (necesita el JSON).',
     '¿Se acepta que en Wyscout defensa de área y duelo en la posición se midan igual?'),
    ('CB_004', 'Wyscout: pierde el % de entradas logradas y las recuperaciones; queda igual que CB_001.',
     'Ídem.'),
    ('CB_005', 'SICS: sin dato (las métricas de duelo fuera de la posición salen del JSON). Wyscout: '
               'duelos, entradas y amarillas, sin zona.',
     '¿Es suficiente la lectura de Wyscout?'),
    ('WG_003', 'SICS: sin dato (juego interior = carril interior, del JSON). Wyscout: no lo mide (no hay '
               'coordenadas). Hoy no lo mide nadie.',
     'Solo informar: es el criterio más pesado de "Extremo de juego" (19 %) y no tiene dato.'),
    ('SH_004', 'SICS: el 2 altura no existe en SICS. Wyscout: no lo mide (no hay recepciones entre líneas).',
     'Solo informar: es el criterio más pesado del 2 altura y hoy no lo mide nadie.'),
    ('WG_013', 'Criterio añadido por nosotros desde el PDF; su traducción a métricas es propuesta nuestra.',
     '¿Las métricas representan "desequilibrio en estático"?'),
    ('WG_014', 'Criterio añadido por nosotros desde el PDF. Ningún proveedor de eventos mide la velocidad.',
     'Solo informar: es el criterio más pesado de "Extremo profundo" y no tiene dato.'),
    ('FB_016', 'Criterio añadido por nosotros desde el PDF. Igual que WG_014: sin dato.', 'Solo informar.'),
    ('CB_012', 'Los criterios de continuidad (CB_012, FB_015, DM_009, TH_013, WG_012, ST_013) pierden en '
               'Wyscout los balones perdidos, que eran su contrapeso: premian solo el volumen de pases.',
     '¿Se acepta, o se busca otro contrapeso?'),
]

AVISOS = [
    ('Wyscout cubre los últimos 12 meses', 'El export de liga va de finales de octubre de 2025 a finales de '
     'octubre de 2026, no la temporada 2026.'),
    ('Jugadores con menos de 400 minutos', 'El export de Wyscout no les da métricas (en Panamá y Argentina '
     '2.ª el corte es 45). Ya se le preguntó a Diego si puede bajar ese mínimo.'),
    ('Wyscout sin 16 columnas', 'Despejes, balones perdidos y recuperados, entradas logradas, acciones, '
     'asistencias a tiro, saques de meta…: los criterios que las usan se miden con los indicadores que '
     'quedan.'),
    ('SICS sin JSON de partido', 'Se usa solo su CSV de temporada. 13 criterios de zona y secuencia no '
     'tienen dato en SICS, y su peso se reparte.'),
    ('SICS sin 2 altura', 'No distingue al interior del pivote: todos van a Mediocentro.'),
    ('Panamá y Argentina 2.ª', 'Solo tienen Wyscout: SICS no las cubre.'),
    ('Nunca se promedian proveedores', 'SICS y Wyscout se muestran lado a lado; pueden discrepar porque '
     'cuentan distinto.'),
    ('Jugadores que cambiaron de liga', 'Quien se fue a otra liga cubierta sigue en el ranking de su liga '
     'anterior, con el factor de la liga donde juega ahora. Quien se fue a una liga no cubierta, no sale.'),
]


def construir() -> dict[str, pd.DataFrame]:
    ligas = _yaml('pesos_contexto.yaml')['ligas']
    factores = pd.DataFrame([{
        'Liga': l, 'Factor propuesto (provisional)': ligas[l]['factor'],
        'Por qué': str(ligas[l].get('nota', '')).replace('PROVISIONAL (propuesta nuestra, 2026-11-01): ', '')
        .replace('. A confirmar con el club', ''),
        'Factor del club': ''} for l in ALCANCE])
    crit = pd.DataFrame([{'ID': c, 'Criterio': nombre(c), 'Peso en los perfiles': pesos(c),
                          'Qué pasa hoy': q, 'Qué se pregunta': p, 'Respuesta del club': ''}
                         for c, q, p in CRITERIOS])
    estilo = []
    for prov, n in PROVEEDOR.items():
        for cid, v in _yaml(f'indicadores_{prov}.yaml')['criterios'].items():
            for i in v['indicadores']:
                if i.get('sentido') == 'sin_definir':
                    estilo.append({'Proveedor': n, 'ID': cid, 'Criterio': nombre(cid), 'Indicador': i['id'],
                                   'Columnas': ' · '.join(i[k] for k in ('num', 'den') if i.get(k)),
                                   '¿Más es mejor, peor, o depende?': ''})
    return {
        'Agenda': pd.DataFrame(AGENDA, columns=['#', 'Tema', 'Qué se pide decidir', 'Por qué importa',
                                                'Material']).assign(**{'Decisión / notas': ''}),
        'Factores de liga': factores,
        'Criterios a revisar': crit,
        'Estilo': pd.DataFrame(estilo),
        'Avisos': pd.DataFrame(AVISOS, columns=['Aviso', 'Qué significa']),
    }


def escribir(hojas: dict[str, pd.DataFrame]) -> None:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for nombre_hoja, df in hojas.items():
        ws = wb.create_sheet(nombre_hoja)
        ws.append(list(df.columns))
        for c in ws[1]:
            c.font, c.fill = CAB, FONDO
            c.alignment = Alignment(wrap_text=True, vertical='top')
        for fila in df.itertuples(index=False):
            ws.append([None if pd.isna(v) else v for v in fila])
        for i, col in enumerate(df.columns, 1):
            largo = max(len(str(v)) for v in [col, *df[col]])
            ws.column_dimensions[get_column_letter(i)].width = min(max(8, largo + 2), 60)
            for celda in ws[get_column_letter(i)][1:]:
                celda.alignment = Alignment(wrap_text=True, vertical='top')
        ws.freeze_panes = 'B2'
    ws = wb['Agenda']
    ws.insert_rows(1, 2)
    ws['A1'] = 'Reunión con el club · temas a tratar'
    ws['A1'].font = Font(bold=True, size=14)
    ws['A2'] = 'Generado por analysis/gen_agenda_club.py · los factores y pesos salen de config/'
    ws['A2'].font = GRIS
    ws.freeze_panes = 'B4'
    wb.save(OUT)


def main():
    hojas = construir()
    escribir(hojas)
    print(f'{OUT.relative_to(RAIZ)}: ' + ' · '.join(f'{k} {len(v)}' for k, v in hojas.items()))


if __name__ == '__main__':
    main()
