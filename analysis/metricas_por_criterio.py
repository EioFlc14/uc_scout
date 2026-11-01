"""
Definición propia criterio → métricas, construida desde los datos.

Método: para cada uno de los 91 criterios del catálogo se partió del TEXTO del
criterio y del inventario real de columnas de cada fuente —72 de Wyscout, 142
del CSV de SICS, 46 eventos y 171 tags del JSON— y se eligieron las métricas que
efectivamente lo miden. No es una traducción del mapeo del club: se construyó de
forma independiente y después se comparó contra él (columna "vs. mapeo del club"
del Excel generado).

En la mayoría de los criterios ambas definiciones coinciden — el mapeo del club
es bueno. Donde no coinciden es por una de estas razones, y queda anotada:

  · el mapeo cita una métrica que NO EXISTE en el export ("Toques en área" de
    Wyscout, "Despejes" de SICS);
  · la métrica existe pero NO MIDE el criterio (el total de `Tiros` no permite
    calcular "tiro exterior");
  · hay una columna real que MIDE MEJOR el criterio y el mapeo no la usaba
    (`Claims` para el juego aéreo del arquero, el desglose `Set Pieces: *` para
    el balón parado, `no-penalty xG` para la finalización);
  · no hay dato en esa fuente y se dice por qué.

fidelidad:
  'mide'     — las métricas calculan lo que el criterio describe
  'aproxima' — se acercan, pero el criterio incluye algo que no capturan
  'no mide'  — con lo disponible no se puede calcular el criterio

Prefijos en la columna JSON:
  'ev:'     evento del eventing        'tag:'  etiqueta del evento
  'deriv:'  cálculo propio a programar sobre coordenadas o secuencias
"""

# --- alias de las columnas de Wyscout que vienen en pares de dos celdas ---
PARES_WY = {
    'Acciones totales / logradas': ('Acciones totales', 'Acciones logradas'),
    'Tiros / logrados': ('Tiros', 'Tiros a puerta'),
    'Pases / logrados': ('Pases', 'Pases logrados'),
    'Pases largos / logrados': ('Pases largos', 'Pases largos logrados'),
    'Centros / precisos': ('Centros', 'Centros precisos'),
    'Regates / logrados': ('Regates', 'Regates logrados'),
    'Duelos / ganados': ('Duelos', 'Duelos ganados'),
    'Duelos aéreos / ganados': ('Duelos aéreos', 'Duelos aéreos ganados'),
    'Balones perdidos / propia mitad': ('Balones perdidos', 'Balones perdidos en propia mitad'),
    'Balones recuperados / mitad adv.': ('Balones recuperados', 'Balones recuperados en mitad adv.'),
    'Duelos defensivos / ganados': ('Duelos defensivos', 'Duelos defensivos ganados'),
    'Duelos por balón perdido / ganados': ('Duelos por balón perdido', 'Duelos por balón perdido ganados'),
    'Entradas a ras de suelo / logradas': ('Entradas a ras de suelo', 'Entradas a ras de suelo logradas'),
    'Duelos ofensivos / ganados': ('Duelos ofensivos', 'Duelos ofensivos ganados'),
    'Pases en profundidad / logrados': ('Pases en profundidad', 'Pases en profundidad logrados'),
    'Pases en el último tercio / logrados': ('Pases en el último tercio', 'Pases en el último tercio logrados'),
    'Pases hacia el área de penalti/precisos': ('Pases hacia el área de penalti', 'Pases hacia el área de penalti precisos'),
    'Pases hacia adelante / logrados': ('Pases hacia adelante', 'Pases hacia adelante logrados'),
    'Pases hacia atrás / logrados': ('Pases hacia atrás', 'Pases hacia atrás logrados'),
    'Paradas / de reflejos': ('Paradas', 'Paradas de reflejos'),
    'Cesión al arquero / logrados': ('Cesión al arquero', 'Cesión al arquero logrados'),
}

M = {}   # criterio_id -> dict(wy, csv, json, kpi, fid_wy, fid_sics, nota)


def d(cid, wy, csv, js, kpi, fid_wy, fid_sics, nota=''):
    M[cid] = dict(wy=wy, csv=csv, json=js, kpi=kpi,
                  fid_wy=fid_wy, fid_sics=fid_sics, nota=nota)


# =========================== ARQUERO ===========================
d('GK_001',
  ['Paradas', 'Paradas de reflejos', 'Remates en contra', 'Goles recibidos', 'xCG', 'Despejes'],
  ['Saves', 'Hand Saves', 'Foot Saves', 'Shots on Target Suffered', 'Shots on Target Saved',
   'Goals Suffered by Goalkeeper', 'GK Goals Prevented', 'Faced Expected Goals on Target'],
  ['ev:GK Save', 'ev:Shot Against', 'tag:Held', 'tag:Rejected', 'tag:Hand', 'tag:Blocked'],
  '% paradas = Paradas / Remates en contra · goles evitados = xCG − Goles recibidos · '
  'reparto blocaje vs. rechazo = tag Held / tag Rejected',
  'mide', 'mide',
  'SICS distingue mano y pie y trae GK Goals Prevented ya calculado; el JSON separa blocaje '
  '(Held) de rechazo (Rejected), que es justo el matiz del criterio. A SICS le faltan despejes.')

d('GK_002',
  ['Salidas', 'Duelos aéreos', 'Duelos aéreos ganados'],
  ['Claims', 'Aerial Duels', 'Aerial Duels Won'],
  ['ev:GK Claim', 'tag:High Claim', 'ev:Side Balls Against', 'deriv:altura de la intervención'],
  'claims/90 · % de claims retenidos (tag Held vs Not held) · claims por centro recibido',
  'aproxima', 'aproxima',
  'CORRECCIÓN AL MAPEO: decía "no existen claims/punches consistentes". Sí existen: `Claims` en '
  'el CSV de SICS, y `GK Claim` + tags `High Claim` / `Held` / `Not held` en el eventing — que '
  'es justo el matiz del criterio, salir no basta, hay que asegurarla. '
  'PERO EL VOLUMEN ES MÍNIMO: 2 claims en todo el partido de muestra, los dos del arquero rival; '
  'el de la Cato tiene 0. A 1-2 por partido hace falta una temporada entera para que el dato '
  'distinga arqueros. Usar solo como acumulado de temporada, nunca por partido, y leerlo junto '
  'al volumen de centros recibidos: 3 claims con pocos centros puede ser mejor que 10 con muchos. '
  'Por eso queda en "aproxima" y no en "mide". Wyscout solo tiene `Salidas`, que mezcla la salida '
  'aérea con la salida al suelo.')

d('GK_003',
  ['Paradas de reflejos', 'Salidas', 'xCG', 'Goles recibidos'],
  ['Saves', 'Foot Saves', 'GK Goals Prevented', 'Faced Expected Goals on Target'],
  ['ev:GK Save', 'ev:Shot Against', 'tag:From inside the Penalty Area', 'deriv:remate de alto xG cercano'],
  'goles evitados en remates de alto valor · % paradas en remates dentro del área',
  'aproxima', 'aproxima',
  'Ninguna fuente etiqueta el mano a mano. El JSON permite aislar remates dentro del área con '
  'portero como receptor, que es la mejor aproximación disponible, pero no es lo mismo.')

d('GK_004',
  ['Pases', 'Pases logrados', 'Cesión al arquero', 'Cesión al arquero logrados'],
  ['Throws', 'Successful Throws', 'Throwns by Hand', 'Goalkeeper Passes', 'Successful Goalkeeper Passes'],
  ['ev:GK Play', 'tag:Thrown by hand', 'tag:Throw', 'deriv:destino por zona'],
  '% lanzamientos con la mano exitosos · reparto mano/pie · destino por zona',
  'no mide', 'mide',
  'Wyscout no separa la distribución con la mano: `Pases` incluye todo. SICS sí, con Throws / '
  'Throwns by Hand, y el JSON lo confirma con el tag `Thrown by hand`.')

d('GK_005',
  ['Pases', 'Pases logrados', 'Pases largos', 'Pases largos logrados', 'Pases hacia adelante',
   'Balones perdidos en propia mitad', 'Saques de meta', 'Saques de meta cortos', 'Saques de meta largos'],
  ['Goalkeeper Passes', 'Successful Goalkeeper Passes', 'Foot Kicks', 'Lost Possessions in Defensive Half',
   'Passes', 'Accurate Passes'],
  ['ev:GK Play', 'ev:Pass', 'tag:Foot Kick', 'tag:Goal Kick', 'tag:Accurate', 'tag:Short passes'],
  '% pase · % pase largo · reparto corto/largo en saque de meta · pérdidas en salida por 100 pases',
  'mide', 'mide',
  'Wyscout es mejor aquí: separa saque de meta corto y largo en columnas propias, que es la '
  'decisión que el criterio quiere evaluar.')

d('GK_006',
  ['Salidas', 'Despejes'],
  ['Goalkeeper touches outside the penalty box', 'Saves', 'Touches'],
  ['deriv:coordenada de cada evento del arquero', 'ev:GK Position', 'ev:Defensive Action'],
  'acciones fuera del área/90 · altura media de intervención · distancia media a portería',
  'aproxima', 'mide',
  'SICS tiene la columna exacta: toques del portero fuera del área. Wyscout solo tiene `Salidas`, '
  'que no distingue dentro y fuera. Con el JSON se calcula la altura media real. '
  'OJO (2026-08-30): criterios_finales.xlsx le añadió "relación con la línea", que antes '
  'pertenecía a GK_007 y no es medible con eventos. Las métricas de aquí cubren el dominio '
  'del espacio, no la relación con la línea. Pendiente de validar con el club.')

d('GK_007', [], [], [],
  'sin métrica: lo resuelve el ojeador',
  'no mide', 'no mide',
  'Comunicación y liderazgo no generan evento. Es el único criterio del catálogo sin ninguna '
  'traducción posible a dato. Desde 2026-08-30 el club lo dejó como "Comunicación" a secas: '
  '"relación con la línea" pasó a GK_006.')

# =========================== CENTRAL ===========================
d('CB_001',
  ['Duelos defensivos', 'Duelos defensivos ganados', 'Entradas a ras de suelo',
   'Entradas a ras de suelo logradas', 'Interceptaciones', 'Despejes'],
  ['Defensive Duels', 'Defensive Duels Won', 'Tackles', 'Tackles Won', 'Ball Recoveries'],
  ['ev:Duel Won', 'ev:Duel Lost', 'tag:Defensive', 'ev:Intercept', 'tag:Tackle',
   'deriv:filtrar por coordenada dentro del área propia'],
  'acciones defensivas dentro del área propia/90 · % duelos ganados en área · despejes/90',
  'aproxima', 'aproxima',
  'El criterio dice "de área" y ningún agregado separa por zona defensiva: los totales incluyen '
  'las acciones de todo el campo. Solo el JSON permite el filtro real, y a SICS le faltan despejes.')

d('CB_002',
  ['Duelos aéreos', 'Duelos aéreos ganados', 'Despejes'],
  ['Aerial Duels', 'Aerial Duels Won'],
  ['ev:Duel Won', 'ev:Duel Lost', 'tag:Aerial', 'tag:Defensive'],
  '% duelos aéreos ganados · duelos aéreos/90 · despejes/90',
  'mide', 'aproxima',
  'A SICS le faltan despejes, que es la mitad de lo que el criterio evalúa en un central.')

d('CB_003', [], [], ['deriv:coordenadas de la línea defensiva (requiere tracking)'],
  'sin métrica fiable: altura y distancia continuas necesitan tracking',
  'no mide', 'no mide',
  'El eventing solo da la posición cuando hay acción; la coordinación de línea es continua.')

d('CB_004',
  ['Duelos defensivos', 'Duelos defensivos ganados', 'Entradas a ras de suelo',
   'Entradas a ras de suelo logradas', 'Interceptaciones'],
  ['Defensive Duels', 'Defensive Duels Won', 'Defensive Duels Lost', 'Tackles', 'Tackles Won',
   'Suffered Dribbling', 'Ball Recoveries'],
  ['ev:Duel Won', 'ev:Duel Lost', 'tag:Defensive', 'tag:Tackle', 'ev:Intercept', 'ev:Dribbling Suffered'],
  '% duelos defensivos ganados · interceptaciones/90 · % entradas ganadas · veces superado/90',
  'mide', 'mide',
  'SICS aporta `Suffered Dribbling`, que mide directamente lo contrario del criterio (cuántas '
  'veces le ganaron el duelo). Wyscout no lo tiene.')

d('CB_005',
  ['Duelos defensivos', 'Duelos defensivos ganados', 'Entradas a ras de suelo', 'Despejes',
   'Faltas', 'Tarjetas amarillas'],
  ['Defensive Duels', 'Defensive Duels Won', 'Tackles', 'Aggression Index',
   'Decisive Actions Negative', 'Yellow Cards'],
  ['ev:Duel Won', 'ev:Duel Lost', 'ev:Intercept', 'ev:Foul',
   'deriv:coordenada fuera de la zona habitual del jugador'],
  '% duelos ganados fuera de su zona · cortes/90 · faltas por duelo',
  'aproxima', 'aproxima',
  '"Fuera de la posición" es una condición espacial que solo se puede inferir comparando la '
  'coordenada con el mapa habitual del jugador. Los agregados no la separan.')

d('CB_006',
  ['Despejes'],
  [],
  ['deriv:punto final del despeje', 'ev:Ball Line Out'],
  'despejes/90 · % de despejes al campo vs. a la banda · retención tras despeje',
  'aproxima', 'no mide',
  'Wyscout da el volumen pero no la dirección, que es lo que el criterio evalúa. SICS no tiene '
  'despejes de ninguna forma: es su laguna estructural.')

d('CB_007', [], [], ['deriv:posición sin balón durante la posesión propia (requiere tracking)'],
  'sin métrica: la vigilancia correcta no genera evento',
  'no mide', 'no mide')

d('CB_008',
  ['Pases', 'Pases logrados', 'Pases largos', 'Pases hacia adelante', 'Pases hacia adelante logrados',
   'Pases recibidos', 'Balones perdidos en propia mitad'],
  ['Passes', 'Accurate Passes', 'Passes Received', 'Lost Possessions in Defensive Half',
   'xT from passes', 'Touches in the defensive half'],
  ['ev:Pass', 'tag:Accurate', 'tag:Short passes', 'ev:Build up', 'deriv:receptor y coordenada'],
  'pases cortos = Pases − Pases largos · % acierto en corto · pérdidas en salida por 100 pases · '
  'xT generado desde campo propio',
  'mide', 'mide',
  'Los dos sirven. SICS añade xT de pases, que valora la progresión y no solo el acierto.')

d('CB_009',
  ['Pases largos', 'Pases largos logrados', 'Pases hacia adelante', 'Pases en el último tercio',
   'Pases en el último tercio logrados'],
  ['Passes', 'Accurate Passes', 'xT from passes', 'Third Passes'],
  ['ev:Pass', 'tag:Switch Play', 'tag:At least 25 meters', 'tag:Verticalization',
   'deriv:distancia y ángulo del pase'],
  '% acierto en pase largo · cambios de orientación/90 · metros progresados por pase',
  'mide', 'aproxima',
  'Wyscout tiene la columna directa de pase largo. SICS no separa por distancia en el CSV: hay '
  'que derivarlo del JSON con las coordenadas, o usar los tags Switch Play / At least 25 meters.')

d('CB_010',
  ['Duelos aéreos', 'Duelos aéreos ganados', 'Tiros', 'Goles', 'xG'],
  ['Set Pieces: Corner', 'Set Pieces: Central Free Kick', 'Set Pieces: Lateral Free Kick',
   'Head Shot', 'Head Goals', 'Aerial Duels Won', 'xG',
   'Goals on Open Play started from Corner', 'Goals on Open Play started from Lateral FreeKick'],
  ['ev:Set Pieces', 'tag:Corner', 'tag:Central Free Kick', 'tag:Lateral Free Kick',
   'ev:Shot', 'tag:Headed Shot'],
  'remates en ABP/90 · xG de ABP/90 · % duelos aéreos ofensivos ganados',
  'no mide', 'mide',
  'CORRECCIÓN AL MAPEO: no usaba el desglose de balón parado de SICS. Wyscout no permite aislar '
  'las acciones de ABP —sus totales mezclan juego abierto—, así que no puede calcular este '
  'criterio; SICS tiene el tipo de ABP en columnas propias y en el eventing.')

d('CB_011',
  ['Duelos aéreos', 'Duelos aéreos ganados', 'Despejes', 'Interceptaciones'],
  ['Set Pieces Conceded: Corner', 'Set Pieces Conceded: Central Free Kick',
   'Set Pieces Conceded: Lateral Free Kick', 'Aerial Duels', 'Aerial Duels Won'],
  ['ev:Set Pieces Against', 'tag:Corner', 'ev:Duel Won', 'tag:Aerial', 'ev:Shot Against'],
  '% duelos aéreos ganados en ABP defensivo · despejes en ABP/90 · tiros concedidos tras ABP',
  'no mide', 'mide',
  'Mismo caso que CB_010: sin poder aislar el ABP, Wyscout no separa lo defensivo en balón '
  'parado de lo defensivo en juego abierto.')

d('CB_012',
  ['Pases logrados', 'Pases', 'Balones perdidos', 'Pases recibidos'],
  ['Accurate Passes', 'Passes', 'Lost Possessions', 'Passes Received', 'xT from passes'],
  ['ev:Pass', 'ev:Possession Lost', 'ev:Possession Phase', 'deriv:acción siguiente en el idGroup'],
  '% de acciones que mantienen la posesión · pérdidas por 100 acciones',
  'aproxima', 'aproxima',
  'Ambas dan precisión y pérdidas, pero "continuidad" implica que la jugada sigue viva, y eso '
  'solo se comprueba encadenando el evento siguiente.')

# =========================== LATERAL ===========================
d('FB_001',
  ['Duelos defensivos', 'Duelos defensivos ganados', 'Entradas a ras de suelo',
   'Interceptaciones', 'Despejes'],
  ['Defensive Duels', 'Defensive Duels Won', 'Tackles', 'Ball Recoveries'],
  ['ev:Side Balls Against', 'tag:Cross against', 'ev:Duel Won', 'ev:Intercept',
   'deriv:acción defensiva en el mismo idGroup que el centro rival'],
  'acciones defensivas ante centro/90 · % duelos ganados en esas acciones',
  'aproxima', 'aproxima',
  'El criterio es "ante balón lateral". Solo el JSON permite vincular la acción defensiva con el '
  'centro rival mediante idGroup; los agregados dan el total de duelos de todo el partido.')

d('FB_002', [], [], ['deriv:posición en el segundo palo sin contacto (requiere tracking)'],
  'sin métrica: el cierre correcto no genera evento',
  'no mide', 'no mide')

d('FB_003', [], [], ['deriv:coordenadas de la línea defensiva (requiere tracking)'],
  'sin métrica fiable: distancias continuas',
  'no mide', 'no mide')

d('FB_004',
  ['Duelos defensivos', 'Duelos defensivos ganados', 'Entradas a ras de suelo',
   'Interceptaciones', 'Despejes'],
  ['Defensive Duels', 'Defensive Duels Won', 'Tackles', 'Tackles Won', 'Ball Recoveries'],
  ['ev:Duel Won', 'tag:Defensive', 'ev:Intercept', 'tag:Tackle',
   'deriv:filtrar por coordenada dentro del área propia'],
  'acciones defensivas en área propia/90 · % duelos ganados en área',
  'aproxima', 'aproxima',
  'Igual que CB_001: la zona no está en ningún agregado.')

d('FB_005',
  ['Duelos defensivos', 'Duelos defensivos ganados', 'Entradas a ras de suelo',
   'Entradas a ras de suelo logradas'],
  ['Defensive Duels', 'Defensive Duels Won', 'Defensive Duels Lost', 'Suffered Dribbling',
   'Negative Suffered Dribbling', 'Tackles Won'],
  ['ev:Duel Won', 'ev:Duel Lost', 'tag:Defensive', 'ev:Dribbling Suffered', 'tag:Tackle'],
  '% 1x1 ganados · veces superado/90 · % entradas ganadas',
  'mide', 'mide',
  'SICS es más preciso: `Suffered Dribbling` y `Negative Suffered Dribbling` miden exactamente '
  '"ser superado", que es el núcleo del criterio.')

d('FB_006',
  ['Duelos aéreos', 'Duelos aéreos ganados'],
  ['Aerial Duels', 'Aerial Duels Won'],
  ['ev:Duel Won', 'ev:Duel Lost', 'tag:Aerial'],
  '% duelos aéreos ganados · duelos aéreos/90',
  'mide', 'mide')

d('FB_007',
  ['Pases', 'Pases logrados', 'Pases recibidos', 'Centros', 'Pases en el último tercio'],
  ['Passes', 'Accurate Passes', 'Passes Received', 'One-Two', 'xT from passes', 'Third Passes'],
  ['ev:Pass', 'ev:One-Two', 'deriv:red de pases emisor→receptor'],
  'conexiones con extremo e interior/90 · paredes/90 · progresiones combinadas',
  'no mide', 'aproxima',
  'El criterio es relacional: con quién juega. Wyscout entrega totales sin receptor, así que no '
  'puede responderlo. SICS tiene `One-Two` en el CSV y el receptor en el JSON.')

d('FB_008',
  ['Despejes'],
  [],
  ['deriv:punto final del despeje', 'ev:Ball Line Out'],
  'despejes/90 · % al campo vs. a la banda',
  'aproxima', 'no mide',
  'Igual que CB_006.')

d('FB_009',
  ['Duelos defensivos', 'Interceptaciones', 'Entradas a ras de suelo'],
  ['One-Two', 'Defensive Duels', 'Tackles', 'Ball Recoveries'],
  ['deriv:secuencia pase-pase del rival en el mismo idGroup', 'ev:Intercept', 'ev:One-Two Against'],
  'paredes rivales defendidas · cortes tras pared',
  'no mide', 'aproxima',
  'No existe etiqueta defensiva de pared. SICS tiene `One-Two Against` en el eventing, que al '
  'menos identifica la jugada; hay que cruzarla con quién defendía.')

d('FB_010',
  ['Duelos aéreos', 'Duelos aéreos ganados', 'Despejes', 'Interceptaciones'],
  ['Set Pieces Conceded: Corner', 'Set Pieces Conceded: Lateral Free Kick',
   'Aerial Duels', 'Aerial Duels Won'],
  ['ev:Set Pieces Against', 'tag:Corner', 'ev:Duel Won', 'tag:Aerial'],
  '% duelos ABP ganados · despejes en ABP/90',
  'no mide', 'mide',
  'Igual que CB_011: Wyscout no aísla el balón parado.')

d('FB_011',
  ['Carreras en profundidad', 'Regates', 'Regates logrados', 'Pases hacia adelante'],
  ['Dribbling', 'Successful Dribbling', 'xT from carries', 'Touches in the offensive third'],
  ['ev:Ball Carry', 'ev:Dribbling', 'tag:Ends in the offensive third',
   'deriv:metros progresados por conducción'],
  'conducciones progresivas/90 · metros progresados · xT en conducción',
  'aproxima', 'mide',
  'SICS tiene `xT from carries`, que valora la conducción; Wyscout solo cuenta carreras sin '
  'medir cuánto aportaron.')

d('FB_012',
  ['Centros', 'Centros precisos', 'Pases largos', 'Pases largos logrados'],
  ['Crosses', 'Accurate Crosses', 'Early Cross', 'Accurate early crosses', 'Late crosses',
   'Accurate late crosses', 'Cut Back', 'Accurate Cut Back'],
  ['ev:Side Balls', 'tag:Cross', 'tag:Early Cross', 'tag:Late Cross', 'tag:Cut Back', 'tag:Accurate'],
  '% centros precisos · reparto early / late / cut back · % pase largo',
  'mide', 'mide',
  'SICS distingue el tipo de centro (temprano, tardío, atrás), que es una lectura del criterio '
  'que Wyscout no permite.')

d('FB_013',
  ['Regates', 'Regates logrados', 'Duelos ofensivos', 'Duelos ofensivos ganados'],
  ['Dribbling', 'Successful Dribbling', 'Offensive Duels', 'Offensive Duels Won', 'Offensive Duels Lost'],
  ['ev:Dribbling', 'ev:Duel Won', 'tag:Offensive', 'tag:Dribbling'],
  '% regates exitosos · regates/90 · % duelos ofensivos ganados',
  'mide', 'mide',
  'La condición "en estático" no está en ninguna fuente; se mide el desborde en general.')

d('FB_016',
  ['Carreras en profundidad'],
  ['xT from carries'],
  ['ev:Ball Carry', 'deriv:distancia y duración de la conducción'],
  'proxy: conducciones largas/90 · metros por conducción',
  'no mide', 'no mide',
  'La velocidad necesita tracking o GPS. Lo que hay mide que progresó con balón, no a qué '
  'velocidad ni si ganó el pique. Criterio del ojeador.')

d('FB_014',
  ['Pases logrados', 'Pases', 'Balones perdidos en propia mitad', 'Pases hacia adelante'],
  ['Accurate Passes', 'Passes', 'Lost Possessions in Defensive Half', 'xT from passes'],
  ['ev:Pass', 'ev:Pressure', 'deriv:pase con Pressure rival próximo en tiempo y espacio'],
  '% de acierto en pases bajo presión · pérdidas bajo presión',
  'no mide', 'aproxima',
  'ATENCIÓN: el JSON no atribuye `Pressure` a ningún jugador (0 de 31 en la muestra), así que '
  'la presión rival solo se puede situar a nivel equipo. Ninguna fuente da el % de pase bajo '
  'presión de forma limpia.')

d('FB_015',
  ['Pases logrados', 'Balones perdidos', 'Pases recibidos'],
  ['Accurate Passes', 'Lost Possessions', 'Passes Received', 'xT from passes'],
  ['ev:Pass', 'ev:Possession Phase', 'deriv:acción siguiente'],
  '% acciones que mantienen posesión · pérdidas por 100 acciones',
  'aproxima', 'aproxima')

# =========================== MEDIOCENTRO ===========================
d('DM_001', [],
  ['Aggression Index', 'Ball Recoveries'],
  ['deriv:dispersión lateral de las intervenciones (requiere tracking para ser fiable)'],
  'sin métrica fiable: abarcar campo es ocupación sin balón',
  'no mide', 'no mide')

d('DM_002',
  ['Balones recuperados', 'Duelos por balón perdido', 'Duelos por balón perdido ganados',
   'Interceptaciones'],
  ['Ball Recoveries', 'Duels Won', 'Decisive Actions Positive', 'Decisive Actions Negative'],
  ['ev:Transition to Defence', 'ev:Ball Recovery', 'tag:Fast ball recovery',
   'deriv:evento posterior a la disputa en el mismo idGroup'],
  'recuperaciones de segunda jugada/90 · duelos tras pérdida',
  'aproxima', 'aproxima',
  'Wyscout tiene `Duelos por balón perdido`, que es lo más cercano a la segunda jugada. SICS '
  'tiene el tag `Fast ball recovery` en el eventing.')

d('DM_003',
  ['Pases hacia adelante', 'Pases hacia adelante logrados', 'Pases logrados',
   'Pases en el último tercio', 'Pases en el último tercio logrados'],
  ['Accurate Passes', 'xT from passes', 'Passes in the Box', 'Third Passes'],
  ['ev:Pass', 'tag:Verticalization', 'tag:Accurate', 'deriv:metros progresados'],
  '% pase hacia delante · pases progresivos/90 · xT por pase',
  'mide', 'mide',
  'Wyscout separa adelante/atrás en columnas; SICS lo resuelve con xT y el tag Verticalization.')

d('DM_004',
  ['Pases', 'Pases logrados', 'Pases recibidos', 'Balones perdidos en propia mitad'],
  ['Passes', 'Accurate Passes', 'Passes Received', 'Lost Possessions in Defensive Half',
   'Touches in the defensive half', 'Goalkeeper Plays Received'],
  ['ev:Build up', 'ev:Pass', 'tag:Short passes', 'deriv:receptor y coordenada'],
  'recepciones en salida/90 · % pase corto · pérdidas en salida',
  'mide', 'mide',
  'SICS aporta `Goalkeeper Plays Received`: cuántas veces se ofrece para recibir del portero, '
  'que es exactamente el apoyo en primera fase.')

d('DM_005',
  ['Pases largos', 'Pases largos logrados', 'Pases hacia adelante'],
  ['Accurate Passes', 'xT from passes', 'Third Passes'],
  ['ev:Pass', 'tag:Switch Play', 'tag:At least 25 meters', 'deriv:distancia del pase'],
  '% pase largo · cambios de orientación/90 · metros progresados',
  'mide', 'aproxima',
  'Igual que CB_009: SICS no tiene columna de pase largo en el CSV.')

d('DM_006',
  ['Tiros', 'Tiros a puerta', 'xG'],
  ['Shots from Outside the Box', 'Shots on Target from Outside the Box',
   'Shots Goal from Outside The Box', 'xG', 'Shot Quality'],
  ['ev:Shot', 'tag:From outside the Penalty Area', 'tag:On Target', 'tag:Goal'],
  'tiros exteriores/90 · % a puerta desde fuera · goles desde fuera',
  'no mide', 'mide',
  'El export de Wyscout no separa los tiros por zona: `Tiros` es el total e incluye los de '
  'dentro del área. SICS trae las tres columnas de tiro exterior.')

d('DM_007',
  ['Toques en el área de penalti', 'Tiros', 'xG', 'Carreras en profundidad'],
  ['Touches in opposite box', 'Passes Received in the Box', 'Shots from Inside the Box', 'xG'],
  ['ev:Shot', 'tag:Touch in the box', 'deriv:recepciones con coordenada dentro del área'],
  'toques en área/90 · recepciones en área/90 · xG/90',
  'mide', 'mide')

d('DM_008',
  ['Pases', 'Pases hacia adelante', 'Pases hacia atrás', 'Pases recibidos'],
  ['Passes', 'Touches', 'xT from passes'],
  ['deriv:tiempo entre acciones de la misma posesión', 'ev:Possession Phase'],
  'tempo medio · ratio progresión/conservación',
  'no mide', 'aproxima',
  'No hay métrica de ritmo. El JSON permite medir el tiempo entre acciones, que es lo más '
  'cercano, pero sigue siendo una construcción propia sin validar.')

d('DM_009',
  ['Pases logrados', 'Balones perdidos', 'Pases recibidos'],
  ['Accurate Passes', 'Lost Possessions', 'Passes Received'],
  ['ev:Pass', 'ev:Possession Phase'],
  '% continuidad · pérdidas por 100 acciones',
  'aproxima', 'aproxima')

# =========================== 2 ALTURA ===========================
d('SH_001',
  ['Balones recuperados', 'Balones recuperados en mitad adv.', 'Duelos defensivos',
   'Duelos defensivos ganados', 'Interceptaciones'],
  ['Ball Recoveries', 'Ball Recoveries in Offensive Half', 'Defensive Duels', 'Aggression Index'],
  ['ev:Ball Recovery', 'tag:Fast ball recovery', 'ev:Possession Lost', 'ev:Transition to Defence',
   'deriv:recuperación en los N segundos siguientes a la pérdida propia'],
  'recuperaciones en campo rival/90 · recuperaciones en menos de 5 s tras pérdida',
  'aproxima', 'aproxima',
  'ATENCIÓN: `Pressure` del JSON no sirve — ninguno de sus 31 eventos tiene jugador asignado. '
  'El criterio hay que construirlo sobre recuperaciones altas y la ventana temporal del idGroup, '
  'no sobre presiones. Wyscout tiene la columna de recuperaciones en mitad adversaria, que es '
  'un proxy directo y honesto.')

d('SH_002',
  ['Pases recibidos', 'Pases', 'Pases logrados', 'Acciones totales'],
  ['Passes Received', 'Touches', 'Accurate Passes', 'Killer Passes Received'],
  ['ev:Pass', 'ev:Possession Phase', 'deriv:participaciones por posesión del equipo'],
  'recepciones/90 · participaciones por posesión · toques/90',
  'aproxima', 'aproxima',
  'Estar conectado implica ofrecerse aunque no reciba, y eso no genera evento. Los toques y '
  'recepciones son el proxy. SICS añade `Killer Passes Received`: cuántas veces le llega un '
  'pase de ruptura, señal de que estaba en posición de recibirlo.')

d('SH_003', [], [], ['deriv:carrera de retorno (requiere tracking)'],
  'sin métrica: la carrera sin intervención no deja evento',
  'no mide', 'no mide')

d('SH_004',
  ['Pases recibidos', 'Pases hacia adelante', 'Pases hacia adelante logrados'],
  ['Passes Received', 'Killer Passes Received', 'Touches in the offensive third', 'xT from passes'],
  ['ev:Pass', 'deriv:coordenada de recepción entre líneas', 'deriv:orientación de la acción siguiente'],
  'recepciones entre líneas/90 · % de acciones hacia delante tras recibir',
  'no mide', 'aproxima',
  '"Entre líneas" es una zona que ningún agregado delimita. Wyscout da recepciones totales, sin '
  'dónde. SICS acerca con `Killer Passes Received` y toques en tercio ofensivo, y el JSON permite '
  'el cálculo real con la coordenada de recepción.')

d('SH_005',
  ['Carreras en profundidad', 'Pases en profundidad', 'Pases en profundidad logrados',
   'Toques en el área de penalti'],
  ['Passes Received in the Box', 'Touches in the offensive third', 'xT', 'Killer Passes Received'],
  ['ev:Pass', 'tag:Verticalization', 'ev:Offensive Action', 'deriv:recepción tras pase profundo'],
  'recepciones profundas/90 · pases al espacio completados · entradas al área',
  'mide', 'aproxima',
  'Wyscout tiene columnas propias de pase en profundidad y carreras en profundidad, que es '
  'literalmente el criterio. SICS lo aproxima con verticalización y xT.')

d('SH_006',
  ['Toques en el área de penalti', 'Tiros', 'xG', 'Carreras en profundidad'],
  ['Touches in opposite box', 'Passes Received in the Box', 'Shots from Inside the Box', 'xG'],
  ['ev:Shot', 'tag:Touch in the box', 'deriv:llegada al área desde fuera en la misma posesión'],
  'toques en área/90 · recepciones en área/90 · xG/90',
  'aproxima', 'aproxima',
  'El matiz "entrada desde 2ª línea" exige saber de dónde venía el jugador, y eso solo se '
  'reconstruye con la secuencia del JSON. Sin eso, se mide llegada al área en general.')

d('SH_007',
  ['Tiros', 'Tiros a puerta', 'xG'],
  ['Shots from Outside the Box', 'Shots on Target from Outside the Box',
   'Shots Goal from Outside The Box', 'xG', 'Shot Quality'],
  ['ev:Shot', 'tag:From outside the Penalty Area', 'tag:On Target'],
  'tiros exteriores/90 · % a puerta desde fuera · xG por tiro exterior',
  'no mide', 'mide',
  'Wyscout no separa tiros por zona.')

d('SH_008',
  ['Tiros', 'Tiros a puerta', 'Goles', 'xG', 'Toques en el área de penalti'],
  ['Shots from Inside the Box', 'Shots on Target from Inside the Box',
   'Shots Goal from Inside The Box', 'Shots from the Goal area', 'xG', 'no-penalty xG', 'xGOT'],
  ['ev:Shot', 'tag:From inside the Penalty Area', 'tag:On Target', 'tag:Goal'],
  'xG dentro del área/90 · conversión · goles − xG · % a puerta',
  'no mide', 'mide',
  'Wyscout no separa tiros por zona. SICS además distingue el área pequeña y trae npxG, que '
  'evita que un penalti distorsione la finalización.')

d('SH_009',
  ['Acciones totales', 'Acciones logradas', 'Pases', 'Pases logrados', 'Regates',
   'Regates logrados', 'Tiros'],
  ['Accurate Passes', 'Passes', 'Successful Dribbling', 'Dribbling', 'Shot Quality',
   'Lost Possessions'],
  ['ev:Pass', 'ev:Dribbling', 'ev:Shot', 'tag:Accurate', 'ev:Possession Lost'],
  '% acciones exitosas · pérdidas por 100 acciones · calidad del tiro',
  'aproxima', 'aproxima',
  'Los controles, que el criterio nombra explícitamente, no están etiquetados en ninguna fuente. '
  'Wyscout tiene `Acciones totales / logradas` como agregado global, que es un resumen útil.')

d('SH_010',
  ['Pases hacia adelante', 'Pases hacia atrás', 'Pases recibidos', 'Balones perdidos'],
  ['Passes', 'Touches', 'xT from passes'],
  ['deriv:tiempo entre acciones de la misma posesión', 'ev:Possession Phase'],
  'tempo medio · ratio progresión/conservación',
  'no mide', 'aproxima',
  'Igual que DM_008.')

# =========================== 3 ALTURA ===========================
d('TH_001',
  ['Pases recibidos', 'Pases hacia adelante', 'Pases en el último tercio'],
  ['Passes Received', 'Killer Passes Received', 'Killer Passes Received in the Box',
   'Touches in the offensive third', 'xT from passes'],
  ['ev:Pass', 'deriv:coordenada de recepción entre líneas', 'deriv:orientación de la acción siguiente'],
  'recepciones entre líneas/90 · % progresión tras recepción',
  'no mide', 'aproxima',
  'Igual que SH_004. SICS aporta las dos columnas de killer pass recibido, que son la mejor '
  'señal indirecta de haber estado entre líneas.')

d('TH_002',
  ['Carreras en profundidad', 'Pases en profundidad', 'Toques en el área de penalti'],
  ['Passes Received in the Box', 'Touches in the offensive third', 'xT'],
  ['ev:Pass', 'tag:Verticalization', 'deriv:recepción tras pase profundo'],
  'recepciones profundas/90 · entradas al área/90',
  'mide', 'aproxima')

d('TH_003', [], [], ['deriv:dispersión posicional sostenida (requiere tracking)'],
  'sin métrica: la disciplina posicional no se juzga con mapas de evento',
  'no mide', 'no mide')

d('TH_004',
  ['Toques en el área de penalti', 'Tiros', 'xG'],
  ['Touches in opposite box', 'Passes Received in the Box', 'Touches in assist zone', 'xG'],
  ['ev:Shot', 'tag:Touch in the box', 'deriv:recepciones dentro del área'],
  'toques en área/90 · recepciones en área/90 · xG/90',
  'mide', 'mide',
  'SICS añade `Touches in assist zone`, la zona de generación previa al área.')

d('TH_005',
  ['Tiros', 'Tiros a puerta', 'xG'],
  ['Shots from Outside the Box', 'Shots on Target from Outside the Box', 'xG', 'Shot Quality'],
  ['ev:Shot', 'tag:From outside the Penalty Area'],
  'tiros exteriores/90 · % a puerta · xG por tiro',
  'no mide', 'mide')

d('TH_006',
  ['Tiros', 'Tiros a puerta', 'Goles', 'xG'],
  ['Shots from Inside the Box', 'Shots on Target from Inside the Box',
   'Shots Goal from Inside The Box', 'no-penalty xG', 'xGOT'],
  ['ev:Shot', 'tag:From inside the Penalty Area', 'tag:Goal'],
  'xG dentro del área/90 · conversión · goles − xG',
  'no mide', 'mide')

d('TH_007',
  ['Regates', 'Regates logrados', 'Duelos ofensivos', 'Duelos ofensivos ganados'],
  ['Dribbling', 'Successful Dribbling', 'Offensive Duels', 'Offensive Duels Won', 'xT from carries'],
  ['ev:Dribbling', 'ev:Duel Won', 'tag:Offensive', 'ev:Ball Carry'],
  '% regate exitoso · regates/90 · xT en conducción',
  'mide', 'mide')

d('TH_008',
  ['Asistencias', 'Asistencias a tiro', 'xA', 'Second assists',
   'Pases hacia el área de penalti', 'Pases hacia el área de penalti precisos'],
  ['Assists', 'Goal Assists', 'Killer Passes', 'Killer Passes in the Box', 'xA', 'xAs',
   'Assists in the Box', 'Third Passes'],
  ['ev:Assist', 'ev:Killer Pass', 'tag:Assist', 'deriv:pase previo al remate por idGroup'],
  'xA/90 · pases clave/90 · asistencias a tiro/90 · second assists/90',
  'mide', 'mide',
  'Los dos lo cubren bien. Wyscout tiene `Second assists`, que el mapeo del club no usaba y que '
  'mide el pase previo a la asistencia — el "asistente del asistente".')

d('TH_009',
  ['Acciones totales', 'Acciones logradas', 'Pases logrados', 'Regates logrados', 'Tiros'],
  ['Accurate Passes', 'Successful Dribbling', 'Shot Quality', 'Lost Possessions'],
  ['ev:Pass', 'ev:Dribbling', 'ev:Shot', 'tag:Accurate'],
  '% acciones exitosas · pérdidas por 100 acciones',
  'aproxima', 'aproxima',
  'Los controles no están etiquetados en ninguna fuente.')

d('TH_010',
  ['Pases hacia adelante', 'Pases hacia el área de penalti', 'Regates', 'xA'],
  ['xT', 'xT from passes', 'xT from carries', 'Killer Passes', 'Touches in the offensive third'],
  ['deriv:tiempo entre recepción y acción en el último tercio', 'ev:Ball Carry'],
  'xT/90 en último tercio · acciones que aceleran la jugada',
  'aproxima', 'aproxima',
  'SICS tiene xT desglosado en pases y conducción, que es lo más cercano a "acelerar en metros '
  'finales". El cambio de ritmo como tal necesita interpretación.')

d('TH_011',
  ['Balones recuperados en mitad adv.', 'Duelos defensivos', 'Duelos defensivos ganados'],
  ['Ball Recoveries in Offensive Half', 'Aggression Index', 'Defensive Duels'],
  ['ev:Ball Recovery', 'tag:Fast ball recovery', 'ev:Possession Lost',
   'deriv:recuperación en los N segundos siguientes a la pérdida'],
  'recuperaciones altas/90 · recuperaciones en menos de 5 s tras pérdida',
  'aproxima', 'aproxima',
  'Igual que SH_001: no usar `Pressure`, no tiene jugador asignado.')

d('TH_012', [], [], ['deriv:carrera de retorno (requiere tracking)'],
  'sin métrica', 'no mide', 'no mide')

d('TH_013',
  ['Pases logrados', 'Balones perdidos', 'Pases recibidos'],
  ['Accurate Passes', 'Lost Possessions', 'Passes Received'],
  ['ev:Pass', 'ev:Possession Phase'],
  '% continuidad · pérdidas por 100 acciones',
  'aproxima', 'aproxima')

# =========================== EXTREMO ===========================
d('WG_001', [],
  ['Foot'],
  ['deriv:pie de ejecución por evento (no está en el dato)'],
  'sin métrica: no hay pie de ejecución por acción',
  'no mide', 'no mide',
  'SICS trae el pie dominante del jugador en `Foot`, pero eso es un atributo fijo, no dice con '
  'qué pie ejecutó cada acción. El criterio pide lo segundo. Va al ojeador.')

d('WG_002', [], [], ['deriv:repetición posicional sostenida (requiere tracking)'],
  'sin métrica', 'no mide', 'no mide')

d('WG_003',
  ['Pases', 'Pases logrados', 'Pases en el último tercio', 'Asistencias a tiro'],
  ['Accurate Passes', 'One-Two', 'Killer Passes', 'xT from passes', 'Touches in the offensive half'],
  ['ev:Pass', 'ev:One-Two', 'deriv:coordenada en carril interior / medio espacio'],
  'pases desde carril interior/90 · paredes/90 · xT por pase',
  'no mide', 'aproxima',
  'El carril es una zona; ningún agregado la delimita. SICS tiene `One-Two`, que es la forma '
  'más característica de asociarse por dentro, y el JSON permite delimitar el medio espacio.')

# WG_004 · Extremo · "Juego al espacio, verticalidad" — RETIRADO el 2026-08-30:
# no aparece en criterios_finales.xlsx. Se conserva comentado porque era uno de los
# criterios del extremo que SÍ tenían dato (mide en Wyscout, aproxima en SICS), así
# que su baja empeora la cobertura del puesto. Ver CLAUDE.md §3.2.
# d('WG_004',
#   ['Carreras en profundidad', 'Pases en profundidad', 'Toques en el área de penalti'],
#   ['Passes Received in the Box', 'Touches in the offensive third', 'xT'],
#   ['ev:Pass', 'tag:Verticalization', 'ev:Ball Carry'],
#   'recepciones profundas/90 · entradas al área/90',
#   'mide', 'aproxima')

d('WG_013',
  ['Regates', 'Regates logrados', 'Duelos ofensivos', 'Duelos ofensivos ganados'],
  ['Dribbling', 'Successful Dribbling', 'Offensive Duels', 'Offensive Duels Won', 'Offensive Duels Lost'],
  ['ev:Dribbling', 'ev:Duel Won', 'tag:Offensive', 'tag:Dribbling'],
  '% regate exitoso · regates/90 · % duelos ofensivos ganados',
  'mide', 'mide',
  'Criterio recuperado del PDF; el Excel del club lo había fusionado con el de velocidad. '
  'La condición "en estático" no la separa ninguna fuente.')

d('WG_014',
  ['Carreras en profundidad'],
  ['xT from carries'],
  ['ev:Ball Carry', 'deriv:distancia y duración de la conducción'],
  'proxy: conducciones largas/90',
  'no mide', 'no mide',
  'La velocidad necesita tracking o GPS. Criterio del ojeador.')

d('WG_006',
  ['Centros', 'Centros precisos', 'Tiros', 'Tiros a puerta', 'xG'],
  ['Crosses', 'Accurate Crosses', 'Early Cross', 'Late crosses', 'Cut Back',
   'Shots', 'Shots on Target', 'Shot Quality', 'xG'],
  ['ev:Side Balls', 'tag:Cross', 'ev:Shot', 'tag:On Target', 'tag:Accurate'],
  '% centros precisos · centros que acaban en remate · % tiros a puerta',
  'mide', 'mide',
  'SICS distingue el tipo de centro; Wyscout da el total y los precisos.')

d('WG_007',
  ['Toques en el área de penalti', 'Tiros', 'Carreras en profundidad'],
  ['Touches in opposite box', 'Passes Received in the Box', 'Shots from Inside the Box'],
  ['deriv:coordenada de origen en el carril opuesto', 'tag:Touch in the box'],
  'llegadas al área desde el lado débil/90 · recepciones en área/90',
  'no mide', 'aproxima',
  'El criterio exige saber desde qué carril llegó. Los agregados dicen que estuvo en el área, '
  'no de dónde vino. Solo el JSON lo resuelve.')

d('WG_008', [], [], ['deriv:posición sin balón en el lado débil (requiere tracking)'],
  'sin métrica', 'no mide', 'no mide')

d('WG_009',
  ['Balones recuperados en mitad adv.', 'Duelos defensivos', 'Duelos defensivos ganados'],
  ['Ball Recoveries in Offensive Half', 'Aggression Index', 'Defensive Duels'],
  ['ev:Ball Recovery', 'tag:Fast ball recovery', 'ev:Possession Lost'],
  'recuperaciones altas/90 · recuperaciones en menos de 5 s tras pérdida',
  'aproxima', 'aproxima',
  'Igual que SH_001: `Pressure` no es utilizable.')

d('WG_010', [], [], ['deriv:carrera de retorno (requiere tracking)'],
  'sin métrica', 'no mide', 'no mide')

d('WG_011',
  ['Duelos defensivos', 'Duelos defensivos ganados', 'Entradas a ras de suelo',
   'Entradas a ras de suelo logradas'],
  ['Defensive Duels', 'Defensive Duels Won', 'Suffered Dribbling', 'Tackles Won'],
  ['ev:Duel Won', 'ev:Duel Lost', 'tag:Defensive', 'ev:Dribbling Suffered'],
  '% duelos defensivos ganados · veces superado/90',
  'mide', 'mide')

d('WG_012',
  ['Pases logrados', 'Balones perdidos', 'Pases recibidos'],
  ['Accurate Passes', 'Lost Possessions', 'Passes Received'],
  ['ev:Pass', 'ev:Possession Phase'],
  '% continuidad · pérdidas por 100 acciones',
  'aproxima', 'aproxima')

# =========================== DELANTERO ===========================
d('ST_001',
  ['Duelos ofensivos', 'Duelos ofensivos ganados', 'Pases recibidos', 'Faltas recibidas'],
  ['Offensive Duels', 'Offensive Duels Won', 'Passes Received', 'Fouls Suffered',
   'Duels Won on Foul', 'One-Two'],
  ['ev:Duel Won', 'tag:Offensive', 'ev:Foul Suffered', 'ev:One-Two',
   'deriv:acción siguiente a la recepción de espaldas'],
  '% duelos ofensivos ganados · faltas recibidas/90 · descargas completadas',
  'aproxima', 'aproxima',
  'Recibir de espaldas no está etiquetado. `Faltas recibidas` y duelos ofensivos son el proxy '
  'clásico. SICS añade `Duels Won on Foul`, duelos ganados por falta.')

d('ST_002',
  ['Duelos aéreos', 'Duelos aéreos ganados'],
  ['Aerial Duels', 'Aerial Duels Won'],
  ['ev:Duel Won', 'ev:Duel Lost', 'tag:Aerial', 'tag:Offensive'],
  '% duelos aéreos ganados · duelos aéreos/90',
  'mide', 'mide')

d('ST_003',
  ['Pases', 'Pases logrados', 'Asistencias a tiro', 'Pases recibidos'],
  ['Accurate Passes', 'One-Two', 'Killer Passes', 'Third Passes', 'xT from passes'],
  ['ev:Pass', 'ev:One-Two', 'tag:Third Pass', 'deriv:red de pases'],
  '% pase · paredes/90 · pases clave/90',
  'aproxima', 'mide',
  'SICS tiene `One-Two` y `Third Passes`, que son las dos formas concretas del juego asociativo. '
  'Wyscout solo da el % de pase global.')

d('ST_004',
  ['Carreras en profundidad', 'Pases en profundidad', 'Fuera de juego',
   'Toques en el área de penalti'],
  ['Offsides', 'Passes Received in the Box', 'Touches in opposite box', 'xT'],
  ['ev:Offside', 'ev:Pass', 'tag:Verticalization', 'deriv:recepción tras pase profundo'],
  'recepciones profundas/90 · fueras de juego/90 · entradas al área/90',
  'mide', 'aproxima',
  'El fuera de juego es señal de ataque a la espalda: los dos lo tienen. Wyscout añade carreras '
  'en profundidad, que es la métrica directa del criterio.')

d('ST_005',
  ['Tiros', 'Asistencias a tiro', 'Pases hacia el área de penalti', 'Balones perdidos'],
  ['Shots from Inside the Box', 'Killer Passes in the Box', 'Assists in the Box',
   'Accurate Passes in the Box', 'Lost Possessions'],
  ['ev:Shot', 'ev:Pass', 'ev:Possession Lost', 'deriv:secuencia de acciones dentro del área'],
  'ratio tiro / pase clave dentro del área · pérdidas en área · xG por posesión en área',
  'no mide', 'aproxima',
  'El criterio compara opciones dentro del área: rematar, asistir o conservar. Wyscout no separa '
  'nada por zona, así que no puede plantear la comparación. SICS tiene las tres acciones '
  'delimitadas al área, que es justo lo que hace falta.')

d('ST_006',
  ['Tiros', 'Tiros a puerta', 'Goles', 'xG'],
  ['Shots', 'Shots on Target', 'Goals', 'xG', 'no-penalty xG', 'open-play xG', 'xGOT',
   'Shot Quality', 'Goals on Penalty'],
  ['ev:Shot', 'tag:On Target', 'tag:Goal', 'tag:Off Target', 'tag:Blocked', 'tag:Post'],
  'goles − npxG · % a puerta · conversión · xGOT − xG (calidad del golpeo)',
  'aproxima', 'mide',
  'SICS trae npxG y open-play xG, que aíslan los penaltis: sin eso, un penaltista parece mejor '
  'finalizador de lo que es. Y xGOT permite separar la selección del remate de la calidad del '
  'golpeo. Wyscout solo tiene xG total.')

d('ST_007',
  ['Goles', 'Tiros', 'Duelos aéreos ganados'],
  ['Head Shot', 'Head Goals', 'xG'],
  ['ev:Shot', 'tag:Headed Shot', 'tag:Goal'],
  'remates de cabeza/90 · goles de cabeza/90 · conversión de cabeza',
  'no mide', 'mide',
  'Wyscout no identifica el remate de cabeza en su export: `Tiros` y `Goles` son totales. '
  'SICS tiene las dos columnas y el JSON el tag `Headed Shot`.')

d('ST_008',
  ['Regates', 'Regates logrados', 'Tiros', 'xG'],
  ['Dribbling', 'Successful Dribbling', 'xT from carries', 'Shots', 'xG', 'Goals Provoked'],
  ['ev:Dribbling', 'ev:Shot', 'ev:Ball Carry', 'deriv:secuencia individual sin pase intermedio'],
  'regates exitosos/90 · xT en conducción/90 · xG tras acción individual',
  'aproxima', 'mide',
  'SICS tiene `xT from carries` y `Goals Provoked`, que valoran la amenaza generada por cuenta '
  'propia. Wyscout cuenta regates pero no su consecuencia.')

d('ST_009',
  ['Duelos defensivos', 'Duelos defensivos ganados', 'Balones recuperados en mitad adv.',
   'Interceptaciones', 'Faltas'],
  ['Defensive Duels', 'Defensive Duels Won', 'Ball Recoveries in Offensive Half',
   'Aggression Index'],
  ['ev:Duel Won', 'tag:Defensive', 'ev:Ball Recovery', 'ev:Foul',
   'deriv:recuperaciones con coordenada en campo rival'],
  'recuperaciones en campo rival/90 · duelos defensivos/90 · índice de agresividad',
  'aproxima', 'aproxima',
  'Criterio consolidado (absorbe el antiguo ST_010). NO usar presiones/90: `Pressure` no tiene '
  'jugador asignado en el JSON. Wyscout da recuperaciones en mitad adversaria, que es el proxy '
  'correcto para la presión de un delantero.')

d('ST_011', [], [], ['deriv:carrera de retorno (requiere tracking)'],
  'sin métrica', 'no mide', 'no mide')

d('ST_012',
  ['Duelos', 'Duelos ganados', 'Faltas recibidas'],
  ['Duels', 'Duels Won', 'Suffered Dribbling', 'Fouls Suffered', 'Duels Won on Foul'],
  ['ev:Duel Won', 'ev:Duel Lost', 'ev:Dribbling Suffered', 'ev:Foul Suffered'],
  '% duelos ganados · veces superado/90 · faltas recibidas/90',
  'mide', 'mide',
  'El criterio mezcla proteger el balón y no ser superado; ambas fuentes cubren las dos caras.')

d('ST_013',
  ['Pases logrados', 'Balones perdidos', 'Pases recibidos'],
  ['Accurate Passes', 'Lost Possessions', 'Passes Received', 'One-Two'],
  ['ev:Pass', 'ev:Possession Phase', 'deriv:acción siguiente'],
  '% continuidad · pérdidas por 100 acciones · descargas completadas',
  'aproxima', 'aproxima')


# ============================================================================
# CORRECCIONES DE SIMETRÍA — revisión del 2026-09-06
# ============================================================================
# Al construir el archivo por proveedor se cruzó, criterio a criterio, qué
# métrica usa una fuente y si la equivalente directa de la otra estaba puesta.
# Aparecieron 27 asimetrías. Las de abajo son OMISIONES: la columna equivalente
# existe y debía estar. Casi todas son la mitad "total" de un par del que solo
# se había puesto la mitad "éxito" — sin el total no se puede calcular el
# porcentaje que el propio KPI pide. Es el mismo defecto que se le detectó al
# mapeo del club (CLAUDE.md §4.9).
#
# NO se corrigen las asimetrías deliberadas, que son dos:
#   · CB_009 — Wyscout tiene `Pases largos`, la columna exacta del criterio;
#     SICS no separa por distancia y tiene que ir con totales. Añadir `Pases`
#     a Wyscout empeoraría la medición, no la mejoraría.
#   · DM_002 — Wyscout tiene `Duelos por balón perdido`, más específico que el
#     `Duels Won` genérico que usa SICS. Misma razón.
# Una asimetría no es un error cuando una fuente tiene mejor columna que la otra.

_SIMETRIA = {
    # criterio: (métricas a añadir en Wyscout, métricas a añadir en SICS-CSV)
    'CB_001': (['Balones recuperados'], []),
    'CB_004': (['Balones recuperados'], []),
    'FB_001': (['Balones recuperados'], []),
    'FB_004': (['Balones recuperados'], []),
    'DM_003': ([], ['Passes']),
    'DM_007': ([], ['Shots']),
    'DM_009': ([], ['Passes']),
    'FB_005': ([], ['Tackles', 'Tackles Won']),
    'FB_015': ([], ['Passes']),
    'SH_002': ([], ['Passes']),
    'SH_006': ([], ['Shots']),
    'SH_009': ([], ['Shots']),
    'ST_003': ([], ['Passes', 'Passes Received']),
    'ST_009': ([], ['Ball Recoveries', 'Fouls']),
    'ST_013': ([], ['Passes']),
    'TH_004': ([], ['Shots']),
    'TH_009': ([], ['Passes', 'Shots']),
    'TH_010': ([], ['xA']),
    'TH_011': ([], ['Ball Recoveries']),
    'TH_013': ([], ['Passes']),
    'WG_009': ([], ['Ball Recoveries']),
    'WG_011': ([], ['Tackles', 'Tackles Won']),
    'WG_012': ([], ['Passes']),
    # `Faltas` de Wyscout se usaba en CB_005 y su equivalente `Fouls` de SICS no
    'CB_005': ([], ['Fouls']),
}
for _cid, (_wy, _sc) in _SIMETRIA.items():
    for _m in _wy:
        if _m not in M[_cid]['wy']:
            M[_cid]['wy'].append(_m)
    for _m in _sc:
        if _m not in M[_cid]['csv']:
            M[_cid]['csv'].append(_m)
