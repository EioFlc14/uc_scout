"""
Catálogo de criterios del club y sus PERFILES por puesto.

Fuente de verdad: `data/260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx`
(hoja `1.Criterios`). 91 criterios, 8 puestos, **12 perfiles**.

Un perfil es un vector de pesos sobre el MISMO catálogo de criterios del puesto:
todos los perfiles de un puesto usan los mismos `criterio_id`, en el mismo orden,
y cada uno suma 1.00. Lo único que cambia entre perfiles es cuánto pesa cada
criterio. Ver CLAUDE.md §3.4.

Cuatro puestos tienen dos perfiles (Central, Lateral, Extremo, Delantero) y cuatro
tienen uno solo (Arquero, Mediocentro, 2 altura, 3 altura) — decisión del club, no
un pendiente.

`PESOS` son los **pesos por defecto**: la media simple de los perfiles del puesto
(§5.19). Es lo que usa el ranking por defecto. Para ordenar por un perfil concreto
se usa `PERFILES[<perfil_id>]['pesos']`.

SUSTITUYE a la ponderación del 2026-08-30 (`criterios_finales.xlsx`): en Central,
Lateral, Extremo y Delantero el club reescribió también los pesos del primer
perfil, así que aquella ponderación no describe hoy a ningún perfil. En Arquero,
Mediocentro, 2 altura y 3 altura los pesos son idénticos a los de entonces
(verificado).

Los `criterio_id` no cambian. Tampoco cambia el catálogo: siguen siendo 91.

Módulo sin efectos: solo datos. Lo importan gen_cobertura.py, gen_metricas.py,
gen_comparacion.py y gen_config.py.
"""

# --- ids retirados del catálogo: quemados, no se reutilizan ---
RETIRADOS_CATALOGO = {
    'WG_005': 'Extremo · fusionaba WG_013 y WG_014 (retirado 2026-08-15).',
    'SH_011': '2 altura · duplicaba SH_002 (retirado 2026-08-15).',
    'ST_010': 'Delantero · duplicaba ST_009, consolidado en él (retirado 2026-08-15).',
    'WG_004': 'Extremo · "Juego al espacio, verticalidad": no está en '
              'criterios_finales.xlsx (retirado 2026-08-30).',
}

# --- catálogo: (puesto, id, criterio tal como aparece en criterios_finales.xlsx) ---
CATALOGO = [
    # Arquero — 7 criterios
    ('Arquero', 'GK_001', 'Blocaje, desvio, despeje (calidad técnica)'),
    ('Arquero', 'GK_002', 'Juego aéreo'),
    ('Arquero', 'GK_003', '1X1'),
    ('Arquero', 'GK_004', 'Juego de manos (saque, toma de decisión)'),
    ('Arquero', 'GK_005', 'Juego de pies (golpeos, toma de decision)'),
    ('Arquero', 'GK_006', 'Dominio del espacio,relación con la línea (ubicación)'),
    ('Arquero', 'GK_007', 'Comunicación'),

    # Central — 12 criterios
    ('Central', 'CB_001', 'Defensa de área'),
    ('Central', 'CB_002', 'Juego aéreo'),
    ('Central', 'CB_003', 'Coordinación con su línea, altura y distancia con su línea'),
    ('Central', 'CB_004', 'Duelo Defensa en la posición, marcaje y anticipación'),
    ('Central', 'CB_005', 'Duelo Defensa fuera de la posición, contundente y expeditivo en el corte'),
    ('Central', 'CB_006', 'Despejes orientados (laterales y dentro del campo)'),
    ('Central', 'CB_007', 'Vigilancias ofensivas (Concentración de los alejados)'),
    ('Central', 'CB_008', 'Salida de balón (juego en corto)'),
    ('Central', 'CB_009', 'Capacidad de desplazamiento de balón, jugar lejos (Precisión, calidad media y larga dist)'),
    ('Central', 'CB_010', 'ABP ofensivo'),
    ('Central', 'CB_011', 'ABP defensivo'),
    ('Central', 'CB_012', 'Continuidad en el juego'),

    # Lateral — 16 criterios
    ('Lateral', 'FB_001', 'Orientación en balones laterales como próximo'),
    ('Lateral', 'FB_002', 'Orientacion en balones laterales como alejado'),
    ('Lateral', 'FB_003', 'Coordinación con su línea'),
    ('Lateral', 'FB_004', 'Defensa de área, orientacion y marcaje'),
    ('Lateral', 'FB_005', '1x1 defensivo'),
    ('Lateral', 'FB_006', 'Juego aereo'),
    ('Lateral', 'FB_007', 'Relación con su extremo e interior'),
    ('Lateral', 'FB_008', 'Despejes orientados (laterales y dentro del campo)'),
    ('Lateral', 'FB_009', 'Defensa de pared'),
    ('Lateral', 'FB_010', 'ABP Defensivo'),
    ('Lateral', 'FB_011', 'Con recorrido (Jugar desde el sitio)'),
    ('Lateral', 'FB_012', 'Calidad en los golpeos (Despl y centros)'),
    ('Lateral', 'FB_013', 'Desequilibrio en estático'),
    ('Lateral', 'FB_016', 'Desequilibrio por velocidad'),
    ('Lateral', 'FB_014', 'Pase bajo presión'),
    ('Lateral', 'FB_015', 'Continuidad en el juego'),

    # Mediocentro — 9 criterios
    ('Mediocentro', 'DM_001', 'Equilibrio ataque defensa, abarcar campo (defensa amplitud)'),
    ('Mediocentro', 'DM_002', 'Equilibrio defensa ataque (ajustes para equilibrar equipo ante posibles descompensaciones, 2ªs jugadas)'),
    ('Mediocentro', 'DM_003', 'Dar continuidad al juego jugando hacia delante'),
    ('Mediocentro', 'DM_004', 'Salida de balón en corto'),
    ('Mediocentro', 'DM_005', 'Desplazamiento de balón (media larga distancia)'),
    ('Mediocentro', 'DM_006', 'Tiro exterior'),
    ('Mediocentro', 'DM_007', 'Llegada a área'),
    ('Mediocentro', 'DM_008', 'Control del ritmo de juego'),
    ('Mediocentro', 'DM_009', 'Continuidad en el juego'),

    # 2 altura — 10 criterios
    ('2 altura', 'SH_001', 'Presión tras pérdida, evitar progresión'),
    ('2 altura', 'SH_003', 'Retorno'),
    ('2 altura', 'SH_004', 'Ubicación sin balon, saber jugar entre líneas(Perfilarse para jugar hacia delante)'),
    ('2 altura', 'SH_005', 'Juego al espacio (no solo al pie), verticalidad'),
    ('2 altura', 'SH_006', 'Llegada a área (Entrada 2ª línea)'),
    ('2 altura', 'SH_007', 'Tiro exterior'),
    ('2 altura', 'SH_008', 'Capacidad de remate (dentro de área)'),
    ('2 altura', 'SH_009', 'Calidad técnica; controles, pases, golpeos, tiros'),
    ('2 altura', 'SH_010', 'Control del ritmo de juego'),
    ('2 altura', 'SH_002', 'Continuidad en el juego'),

    # 3 altura — 13 criterios
    ('3 altura', 'TH_001', 'Ubicación sin balon en MCB, saber jugar entre líneas (perfilarse para jugar hacia delante)'),
    ('3 altura', 'TH_002', 'Juego al espacio (no solo al pie), verticalidad'),
    ('3 altura', 'TH_003', 'Jugar en el sitio'),
    ('3 altura', 'TH_004', 'Llegada a área'),
    ('3 altura', 'TH_005', 'Tiro exterior'),
    ('3 altura', 'TH_006', 'Capacidad de remate (dentro de área)'),
    ('3 altura', 'TH_007', 'Desborde'),
    ('3 altura', 'TH_008', 'Ultimo pase, asistente'),
    ('3 altura', 'TH_009', 'Calidad técnica; controles, pases, golpeos, tiros'),
    ('3 altura', 'TH_010', 'Control del ritmo de juego, acelerar en metros finales'),
    ('3 altura', 'TH_011', 'Presión tras pérdida, evitar progresión'),
    ('3 altura', 'TH_012', 'Retorno'),
    ('3 altura', 'TH_013', 'Continuidad en el juego'),

    # Extremo — 12 criterios
    ('Extremo', 'WG_001', 'Saber jugar por ambos perfiles'),
    ('Extremo', 'WG_002', 'Jugar en el sitio'),
    ('Extremo', 'WG_003', 'Juego interior (capacidad de asociarse por dentro)'),
    ('Extremo', 'WG_014', 'Desequilibrio por velocidad'),
    ('Extremo', 'WG_013', 'Desequilibrio en estático'),
    ('Extremo', 'WG_006', 'Calidad técnica, centro y tiro'),
    ('Extremo', 'WG_007', 'Llegada a área desde lado contrario (intencion, ubicación y continuidad)'),
    ('Extremo', 'WG_008', 'Conectado en fase defensiva siendo alejado'),
    ('Extremo', 'WG_009', 'Presión tras pérdida, evitar progresión'),
    ('Extremo', 'WG_010', 'Retornos'),
    ('Extremo', 'WG_011', 'Duelo defensivo, dificil de superar'),
    ('Extremo', 'WG_012', 'Continuidad en el juego'),

    # Delantero — 12 criterios
    ('Delantero', 'ST_001', 'Dar salida, juego de espaldas'),
    ('Delantero', 'ST_002', 'Juego aéreo'),
    ('Delantero', 'ST_003', 'Juego asociativo'),
    ('Delantero', 'ST_004', 'Juego al espacio'),
    ('Delantero', 'ST_005', 'Toma de decisión en área'),
    ('Delantero', 'ST_006', 'Calidad en la finalización'),
    ('Delantero', 'ST_007', 'Remate de cabeza'),
    ('Delantero', 'ST_008', 'Generar peligro de forma individual'),
    ('Delantero', 'ST_009', 'Presencia defensiva'),
    ('Delantero', 'ST_011', 'Retorno'),
    ('Delantero', 'ST_012', 'Difícil de superar'),
    ('Delantero', 'ST_013', 'Continuidad en el juego'),
]

# --- perfiles del club: un vector de pesos por perfil, todos suman 1.00 ---
# perfil_id en minúscula, para que nunca se confunda con un criterio_id (mayúscula).
PERFILES = {
    'arquero': dict(
        puesto='Arquero',
        nombre='Arquero',
        rotulo_archivo='ARQUERO',
        pesos={
            'GK_001': 0.25,
            'GK_002': 0.2,
            'GK_003': 0.12,
            'GK_004': 0.07,
            'GK_005': 0.12,
            'GK_006': 0.15,
            'GK_007': 0.09,
        }),
    'central_area': dict(
        puesto='Central',
        nombre='Central de área',
        rotulo_archivo='DEFENSOR CENTRAL DE ÁREA',
        pesos={
            'CB_001': 0.15,
            'CB_002': 0.16,
            'CB_003': 0.1,
            'CB_004': 0.23,
            'CB_005': 0.07,
            'CB_006': 0.02,
            'CB_007': 0.05,
            'CB_008': 0.05,
            'CB_009': 0.02,
            'CB_010': 0.06,
            'CB_011': 0.07,
            'CB_012': 0.02,
        }),
    'central_espacios': dict(
        puesto='Central',
        nombre='Central de espacios',
        rotulo_archivo='DEFENSOR CENTRAL DE ESPACIOS',
        pesos={
            'CB_001': 0.05,
            'CB_002': 0.1,
            'CB_003': 0.1,
            'CB_004': 0.1,
            'CB_005': 0.27,
            'CB_006': 0.02,
            'CB_007': 0.15,
            'CB_008': 0.1,
            'CB_009': 0.02,
            'CB_010': 0.02,
            'CB_011': 0.05,
            'CB_012': 0.02,
        }),
    'lateral_defensivo': dict(
        puesto='Lateral',
        nombre='Lateral defensivo',
        rotulo_archivo='LATERAL DEFENSIVO',
        pesos={
            'FB_001': 0.12,
            'FB_002': 0.1,
            'FB_003': 0.1,
            'FB_004': 0.1,
            'FB_005': 0.12,
            'FB_006': 0.1,
            'FB_007': 0.03,
            'FB_008': 0.02,
            'FB_009': 0.05,
            'FB_010': 0.08,
            'FB_011': 0.04,
            'FB_012': 0.03,
            'FB_013': 0.02,
            'FB_016': 0.02,
            'FB_014': 0.05,
            'FB_015': 0.02,
        }),
    'lateral_ofensivo': dict(
        puesto='Lateral',
        nombre='Lateral ofensivo',
        rotulo_archivo='LATERAL OFENSIVO',
        pesos={
            'FB_001': 0.12,
            'FB_002': 0.1,
            'FB_003': 0.1,
            'FB_004': 0.04,
            'FB_005': 0.12,
            'FB_006': 0.04,
            'FB_007': 0.06,
            'FB_008': 0.02,
            'FB_009': 0.05,
            'FB_010': 0.03,
            'FB_011': 0.09,
            'FB_012': 0.06,
            'FB_013': 0.05,
            'FB_016': 0.05,
            'FB_014': 0.05,
            'FB_015': 0.02,
        }),
    'mediocentro': dict(
        puesto='Mediocentro',
        nombre='Mediocentro',
        rotulo_archivo='MEDIOCENTRO',
        pesos={
            'DM_001': 0.12,
            'DM_002': 0.15,
            'DM_003': 0.25,
            'DM_004': 0.15,
            'DM_005': 0.12,
            'DM_006': 0.1,
            'DM_007': 0.02,
            'DM_008': 0.07,
            'DM_009': 0.02,
        }),
    'dos_altura': dict(
        puesto='2 altura',
        nombre='2 altura',
        rotulo_archivo='2 ALTURA',
        pesos={
            'SH_001': 0.07,
            'SH_003': 0.07,
            'SH_004': 0.2,
            'SH_005': 0.15,
            'SH_006': 0.1,
            'SH_007': 0.1,
            'SH_008': 0.1,
            'SH_009': 0.12,
            'SH_010': 0.07,
            'SH_002': 0.02,
        }),
    'tres_altura': dict(
        puesto='3 altura',
        nombre='3 altura',
        rotulo_archivo='3 ALTURA',
        pesos={
            'TH_001': 0.15,
            'TH_002': 0.07,
            'TH_003': 0.1,
            'TH_004': 0.08,
            'TH_005': 0.12,
            'TH_006': 0.07,
            'TH_007': 0.1,
            'TH_008': 0.07,
            'TH_009': 0.07,
            'TH_010': 0.05,
            'TH_011': 0.05,
            'TH_012': 0.05,
            'TH_013': 0.02,
        }),
    'extremo_de_juego': dict(
        puesto='Extremo',
        nombre='Extremo de juego',
        rotulo_archivo='EXTREMO DE JUEGO',
        pesos={
            'WG_001': 0.05,
            'WG_002': 0.03,
            'WG_003': 0.19,
            'WG_014': 0.07,
            'WG_013': 0.16,
            'WG_006': 0.1,
            'WG_007': 0.05,
            'WG_008': 0.07,
            'WG_009': 0.12,
            'WG_010': 0.1,
            'WG_011': 0.04,
            'WG_012': 0.02,
        }),
    'extremo_profundo': dict(
        puesto='Extremo',
        nombre='Extremo profundo',
        rotulo_archivo='EXTREMO PROFUNDO',
        pesos={
            'WG_001': 0.05,
            'WG_002': 0.1,
            'WG_003': 0.07,
            'WG_014': 0.23,
            'WG_013': 0.1,
            'WG_006': 0.1,
            'WG_007': 0.05,
            'WG_008': 0.07,
            'WG_009': 0.07,
            'WG_010': 0.1,
            'WG_011': 0.04,
            'WG_012': 0.02,
        }),
    'delantero_posicion': dict(
        puesto='Delantero',
        nombre='Delantero de posición',
        rotulo_archivo='DELANTERO DE POISICIÓN',
        pesos={
            'ST_001': 0.15,
            'ST_002': 0.12,
            'ST_003': 0.03,
            'ST_004': 0.02,
            'ST_005': 0.07,
            'ST_006': 0.25,
            'ST_007': 0.12,
            'ST_008': 0.1,
            'ST_009': 0.05,
            'ST_011': 0.05,
            'ST_012': 0.02,
            'ST_013': 0.02,
        }),
    'delantero_movilidad': dict(
        puesto='Delantero',
        nombre='Delantero de movilidad',
        rotulo_archivo='DELANTERO DE MOVILIDAD',
        pesos={
            'ST_001': 0.05,
            'ST_002': 0.05,
            'ST_003': 0.17,
            'ST_004': 0.12,
            'ST_005': 0.07,
            'ST_006': 0.25,
            'ST_007': 0.05,
            'ST_008': 0.1,
            'ST_009': 0.05,
            'ST_011': 0.05,
            'ST_012': 0.02,
            'ST_013': 0.02,
        }),
}


# --- perfiles de cada puesto, en el orden en que aparecen en el Excel ---
PERFILES_POR_PUESTO = {}
for _pid, _p in PERFILES.items():
    PERFILES_POR_PUESTO.setdefault(_p['puesto'], []).append(_pid)


# --- pesos por defecto: media simple de los perfiles del puesto (§5.19) ---
# Con el score como media ponderada lineal, promediar los N scores de perfil y
# puntuar con la media de los N vectores de peso dan el mismo número, siempre que
# no se renormalice (§5.18). Por eso el ranking por defecto es este vector.
PESOS = {}
for _pos, _pids in PERFILES_POR_PUESTO.items():
    for _cid in PERFILES[_pids[0]]['pesos']:
        PESOS[_cid] = round(
            sum(PERFILES[_p]['pesos'][_cid] for _p in _pids) / len(_pids), 6)


# --- nombres anteriores (PDF), solo para trazabilidad de los renombres ---
NOMBRES_PDF = {
    'GK_006': 'Dominio del espacio (ubicación)',
    'GK_007': 'Comunicación, relación con la línea',
    'DM_002': 'Equilibrio defens ataque (ajustes para equilibrar equipo ante posibles descompensaciones, 2ªs jugadas)',
    'SH_004': 'Ubicación sin balón, saber jugar entre líneas',
    'SH_002': 'Continuidad, está conectado',
    'WG_002': 'Jugar en el sitio, repetir acciones',
}
