"""
Catálogo de criterios del club — fuente de verdad: `data/criterios_finales.xlsx`
(hoja `1.Criterios`). 91 criterios, 8 puestos, con el peso que el club asignó
a cada uno. Cada puesto suma 1.00.

Sustituye al catálogo del PDF (92 criterios) el 2026-08-30. Los `criterio_id` no
cambian: lo que cambió son los nombres para mostrar y la baja de WG_004. Ver
CLAUDE.md §3.2.

Módulo sin efectos: solo datos. Lo importan gen_cobertura.py, gen_metricas.py y
gen_comparacion.py.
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

# --- pesos del club (hoja `1.Criterios`). Cada puesto suma 1.00 ---
PESOS = {
    # Arquero
    'GK_001': 0.25,
    'GK_002': 0.2,
    'GK_003': 0.12,
    'GK_004': 0.07,
    'GK_005': 0.12,
    'GK_006': 0.15,
    'GK_007': 0.09,
    # Central
    'CB_001': 0.07,
    'CB_002': 0.12,
    'CB_003': 0.1,
    'CB_004': 0.17,
    'CB_005': 0.27,
    'CB_006': 0.02,
    'CB_007': 0.07,
    'CB_008': 0.07,
    'CB_009': 0.02,
    'CB_010': 0.02,
    'CB_011': 0.05,
    'CB_012': 0.02,
    # Lateral
    'FB_001': 0.12,
    'FB_002': 0.1,
    'FB_003': 0.1,
    'FB_004': 0.07,
    'FB_005': 0.12,
    'FB_006': 0.07,
    'FB_007': 0.05,
    'FB_008': 0.02,
    'FB_009': 0.05,
    'FB_010': 0.05,
    'FB_011': 0.07,
    'FB_012': 0.05,
    'FB_013': 0.03,
    'FB_016': 0.03,
    'FB_014': 0.05,
    'FB_015': 0.02,
    # Mediocentro
    'DM_001': 0.12,
    'DM_002': 0.15,
    'DM_003': 0.25,
    'DM_004': 0.15,
    'DM_005': 0.12,
    'DM_006': 0.1,
    'DM_007': 0.02,
    'DM_008': 0.07,
    'DM_009': 0.02,
    # 2 altura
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
    # 3 altura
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
    # Extremo
    'WG_001': 0.05,
    'WG_002': 0.05,
    'WG_003': 0.15,
    'WG_014': 0.15,
    'WG_013': 0.12,
    'WG_006': 0.1,
    'WG_007': 0.05,
    'WG_008': 0.07,
    'WG_009': 0.1,
    'WG_010': 0.1,
    'WG_011': 0.04,
    'WG_012': 0.02,
    # Delantero
    'ST_001': 0.1,
    'ST_002': 0.1,
    'ST_003': 0.1,
    'ST_004': 0.07,
    'ST_005': 0.07,
    'ST_006': 0.25,
    'ST_007': 0.07,
    'ST_008': 0.1,
    'ST_009': 0.05,
    'ST_011': 0.05,
    'ST_012': 0.02,
    'ST_013': 0.02,
}

# --- nombres anteriores (PDF), solo para trazabilidad de los renombres ---
NOMBRES_PDF = {
    'GK_006': 'Dominio del espacio (ubicación)',
    'GK_007': 'Comunicación, relación con la línea',
    'DM_002': 'Equilibrio defens ataque (ajustes para equilibrar equipo ante posibles descompensaciones, 2ªs jugadas)',
    'SH_004': 'Ubicación sin balón, saber jugar entre líneas',
    'SH_002': 'Continuidad, está conectado',
    'WG_002': 'Jugar en el sitio, repetir acciones',
}
