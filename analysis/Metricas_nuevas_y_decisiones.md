# Cómo se miden los criterios con datos: métricas nuevas y decisiones

**Para:** gerente deportivo, CD Universidad Católica
**Proyecto:** UC Scout · **Generado:** 2026-11-01
**Configuración de referencia:** `config/indicadores_sics.yaml`, `config/indicadores_wyscout.yaml` y `config/derivadas_sics.yaml` · huella de `config/`: `da9942d09433`

---

## 1. Para qué es este documento

El sistema ya calcula un score para **todos los criterios que el dato de eventos puede medir**: 73 de los 91 con SICS y 55 con Wyscout. Para llegar ahí hubo que tomar decisiones sobre **qué número representa cada criterio**, y varias de esas decisiones son del club, no técnicas.

Este documento explica, en este orden:

1. cómo se pasa de un dato a un score (§2);
2. qué hay de nuevo con SICS: conteos sacados del JSON y **28 métricas nuevas calculadas a partir de las coordenadas y los tiempos** (§3 y §4);
3. qué se hizo con Wyscout y por qué no tiene métricas nuevas (§5);
4. **las decisiones que necesitamos que revise** (§6). Es la sección importante.
5. Al final, un anexo con todos los criterios afectados, indicador por indicador.

> **Lo más importante:** las 28 métricas nuevas de SICS **son una propuesta nuestra**. Ningún proveedor las entrega y no hay contra qué verificarlas. Sus umbrales —cuántos metros, cuántos segundos— los elegimos nosotros. Están en un archivo de configuración y **se cambian sin tocar el programa**. Por eso necesitamos su criterio.

---

## 2. Cómo se pasa de un dato a un score

Cada criterio se mide con varios **indicadores**. Un indicador es una cuenta sencilla sobre el dato del proveedor. Hay cuatro tipos:

| Tipo | Ejemplo | Qué dice |
|---|---|---|
| **Volumen por 90'** | duelos defensivos por 90 minutos | cuánto hace |
| **Porcentaje de acierto** | duelos ganados / duelos disputados | qué tan bien lo hace |
| **Diferencia por 90'** | goles esperados en contra − goles recibidos | cuánto aporta frente a lo esperado |
| **Cociente** | segundos que retiene el balón por recepción | un rasgo de estilo |

Reglas que se aplican siempre:

- **Cada par total / logrado da dos indicadores:** el volumen y el porcentaje. Así un 100 % de acierto en un solo pase no pesa como un 85 % en cincuenta.
- **Dentro de un criterio, todos los indicadores pesan igual.** La priorización del club está en los pesos de cada criterio por perfil, no dentro de él.
- **Cada indicador se compara con los jugadores del mismo puesto, liga y temporada** y se expresa como percentil (0-100). Los indicadores donde "menos es mejor" (pérdidas, regates sufridos) se invierten.
- **Muestras pequeñas:** un jugador con pocos minutos o pocos intentos se acerca a la media de su grupo hasta que acumule datos. Evita que alguien con 3 de 3 aparezca como el mejor.
- **Indicadores de estilo** (`se muestra, no puntúa`): cuando no está claro si más es mejor o peor —por ejemplo, si el arquero saca en corto o en largo— el número se muestra en la ficha del jugador pero **no suma ni resta** al score hasta que el club lo defina.
- **Nunca se mezclan proveedores.** Un score de SICS y uno de Wyscout del mismo jugador son dos lecturas distintas, que se muestran lado a lado y no se promedian.
- **Lo que falta en toda una liga no castiga a nadie.** Si un criterio no tiene dato para ningún jugador de su liga y puesto —porque la liga no trae esa columna o porque aún no hay JSON—, sale del perfil en esa liga y su peso se reparte entre los demás, igual que lo que el proveedor no mide. Así 50 sigue siendo el jugador promedio. Si el dato le falta a **un solo jugador**, ese hueco sí le cuenta, y se ve en su cobertura.

---

## 3. SICS · de dónde salen hoy los datos

**Estado a 2026-11-01.** Ya hay datos reales de **liga entera**: el CSV de temporada de SICS de 27 ligas y temporadas de 14 países, con todos los jugadores de cada liga. Es la base del score. Los **JSON de partido** todavía no han llegado, y son los que alimentan las 28 métricas nuevas de la §4.

Mientras falten, **los 15 criterios de zona y secuencia salen sin dato para todos** y su peso se reparte entre los demás (§2). Algunos pesan mucho en los perfiles del club: *Duelo fuera de la posición* `CB_005` (27 %), *Ubicación entre líneas* `SH_004` (20 %) y `TH_001` (15 %), *Juego interior* `WG_003` (19 %), *Equilibrio defensa-ataque* `DM_002` (15 %). Hoy esos criterios no cuentan, y los perfiles que más los pesan se ordenan solo por el resto. Es la razón principal para pedir los JSON.

Dos detalles del CSV que conviene saber:

- La columna que la interfaz en español de SICS llama **"Despejes" son en realidad las salidas del arquero** (*Claims* en inglés): solo la tienen los porteros. SICS sigue sin despejes, y por eso los despejes orientados (`CB_006`, `FB_008`) solo los mide Wyscout.
- SICS **no distingue al interior (2.ª altura) del pivote**: los dos llegan como "mediocentro defensivo" y hoy se comparan juntos, como Mediocentro.

### 3.1 Conteos que se sacan del JSON

SICS entrega dos archivos por partido: un **CSV con totales por jugador**, que en la muestra trae solo a 12 jugadores de la Cato, y un **JSON con cada evento del partido**, de los dos equipos. Siempre que podemos, contamos desde el JSON, porque así hay dato de los rivales y de todos los jugadores.

Para cada columna del CSV escribimos una **receta**: qué eventos del JSON la reproducen. Después la comparamos con el CSV jugador por jugador:

- si coincide en todos y hay evidencia suficiente, se usa el JSON (**48 columnas**);
- si coincide pero con poca evidencia —típicamente datos de arquero, donde solo hay uno por equipo—, se sigue usando el CSV hasta tener más partidos (**24 columnas**);
- **ninguna receta falla.**

Recetas nuevas en esta etapa: paradas totales y con la mano, tiros a puerta recibidos y atajados, goles recibidos por el arquero, saques con la mano, duelos ganados con falta recibida, y goles por zona y de cabeza.

**Hallazgo:** cuando un tiro rival es bloqueado por un defensor, SICS lo asigna **al defensor que lo bloquea, no al arquero**. Hubo que excluir los bloqueados para que los "tiros a puerta recibidos" del arquero coincidan con el CSV.

---

## 4. SICS · las 28 métricas nuevas

Hay 15 criterios cuya esencia es **dónde** o **cuándo** pasa la acción: defender el área propia, recibir entre líneas, reaccionar a la pérdida… Ningún total por partido lo distingue. Un "duelos defensivos" sin zona mide lo mismo para *Defensa de área* que para *Duelo en la posición*, y el ranking no podría separarlos.

El JSON sí trae la **coordenada** y el **momento** de cada acción. Con eso calculamos 28 métricas nuevas.

### 4.1 Cómo es el dato, y por qué importa

Antes de calcular verificamos cuatro cosas del JSON en el partido de muestra:

- **La cancha mide 105 × 68 y cada equipo ataca hacia la derecha** (x = 105). El área propia de cualquier jugador es siempre x < 16,5.
- **El tiempo de cada evento corresponde al clip de vídeo, que está centrado en la acción.** El instante real es la mitad del clip. Sin esta corrección los tiempos tienen hasta 2 segundos de error, y en una ventana de 3 segundos eso es mucho.
- **Killer pass, centro, asistencia y pared no son acciones aparte:** son marcas sobre un pase que ya existe. Contarlos junto a los pases sería contar dos veces.
- **La "presión" de SICS no es una acción de un jugador, sino una fase en la que un equipo presiona** (de 16 a 75 segundos). Por eso nunca tiene jugador asignado. Sí sirve para saber si un pase se dio bajo presión.

### 4.2 Las métricas, en lenguaje de cancha

Los números entre corchetes son **umbrales que elegimos nosotros** y que se pueden cambiar.

**Defensa de área — `CB_001` Central, `FB_004` Lateral**
- Acciones defensivas (duelos, intercepciones, recuperaciones) **dentro del área propia**: x < 16,5 m y dentro del ancho del área (40,32 m).
- Duelos defensivos en el área propia, y el % ganado.

**Duelo fuera de la posición — `CB_005` Central**
- Duelos defensivos e intercepciones **por delante de los [30 m] desde su portería, o fuera del ancho del área**. Es el central que sale a cortar.
- El % de esos duelos que gana.
- Se suman faltas (estilo, no puntúa) y amarillas (menos es mejor).

**Orientación ante el centro rival — `FB_001` Lateral**
- Acciones defensivas en campo propio en los **[3 s]** siguientes a un centro del rival, y los duelos ganados en esa ventana.

**Defensa de pared — `FB_009` Lateral**
- Acciones defensivas en los **[4 s]** siguientes a una pared del rival. *Es escasa: 8 paredes en todo el partido de muestra.*

**Pase bajo presión — `FB_014` Lateral**
- Pases dados **mientras el rival está en una fase de presión**, y su % de acierto. Se suman las pérdidas en campo propio (menos es mejor).

**Equilibrio defensa-ataque — `DM_002` Mediocentro**
- **Segundas jugadas:** recuperaciones en los **[3 s]** siguientes a un duelo aéreo. *Salen pocas: SICS casi nunca registra la recuperación que sigue al aéreo.*
- **Reacción a la pérdida:** duelos y recuperaciones en los **[5 s]** siguientes a una pérdida de su propio equipo. Es la contrapresión.

**Control del ritmo — `DM_008` Mediocentro, `SH_010` 2 altura**
- **Tiempo de retención:** segundos entre recibir y soltar el pase (se descartan los mayores de [10 s], que son interrupciones). En la muestra, la media es de unos 3 s.
- **Pases progresivos:** pases precisos que avanzan al menos **[10 m]** hacia la portería rival.
- *Decisión pendiente (§6):* retener y acelerar son las dos caras del criterio, así que el tiempo de retención y el % de pases progresivos **se muestran pero no puntúan**.

**Ubicación entre líneas — `SH_004` 2 altura, `TH_001` 3 altura**
- **Recepciones entre líneas:** pases recibidos en campo rival, **por delante del área y dentro de su ancho**.
- De esas, el % en que el jugador **sigue hacia delante**: su siguiente acción, en menos de [10 s], es un pase que avanza [10 m] o más, una conducción, un regate o un tiro. Es el "perfilarse para jugar hacia delante".
- *Sin datos de tracking no se sabe dónde están las líneas del rival:* "entre líneas" es una zona fija del campo. Es amplia —219 recepciones en el partido de muestra— y conviene ajustarla (§6).

**Juego interior — `WG_003` Extremo**
- Pases dados y recibidos en campo rival **dentro del ancho del área** (carril interior), y su % de acierto.

**Llegada desde el lado contrario — `WG_007` Extremo**
- Pases recibidos **en el área rival** que salen del **lado opuesto** al lado habitual del jugador, al menos **[10 m]** pasado el centro. El lado habitual es la mediana de la posición lateral de sus acciones en el partido.

**Relación con su extremo e interior — `FB_007` Lateral**
- Pases precisos a compañeros **de su mismo lado y por delante de él**. El dato no dice quién es el extremo; se deduce por posición media.

**Toma de decisión en el área — `ST_005` Delantero**
- Acciones con balón que empiezan **en el área rival**.
- De ellas, el % que termina en **tiro o pase de gol**, y el % que termina en **pérdida** (menos es mejor).

### 4.3 Qué está comprobado y qué no

| Comprobado en el partido de muestra | No comprobado |
|---|---|
| Que el instante real es la mitad del clip | Que los umbrales sean los adecuados |
| Que las marcas de pase no duplican pases | Que estas métricas ordenen bien a los jugadores |
| Coherencia: lo ganado nunca supera al total; las zonas no se solapan; el arquero tiene acciones en su área y ninguna en la rival | Su estabilidad con más partidos: hoy hay uno solo |

Lo que no está comprobado **solo se puede comprobar con usted**: calcular estas métricas para el plantel propio y ver si coinciden con lo que el cuerpo técnico sabe de sus jugadores.

---

## 5. Wyscout

Wyscout entrega **totales por jugador y partido**: sin coordenadas y sin eventos. Por eso **no tiene métricas nuevas**: todo lo que se puede medir con Wyscout sale directamente de sus columnas.

Con esta etapa **Wyscout queda completo: los 55 criterios que puede medir tienen indicadores**. Diferencias con SICS que conviene conocer:

- **Defensa de área, duelo fuera de la posición y orientación ante el centro** (`CB_001`, `CB_005`, `FB_001`, `FB_004`) se miden en Wyscout con **totales sin zona**: duelos, intercepciones, despejes. Es todo lo que Wyscout tiene para esos criterios, y **nunca va a poder separarlos por zona**. En SICS sí se separan.
- **Wyscout sí trae despejes**, que SICS no tiene. Por eso los dos criterios de **despejes orientados** (`CB_006`, `FB_008`) solo se miden con Wyscout.
- **Goles evitados por el arquero** = goles esperados en contra (`xCG`) − goles recibidos, por 90'.
- **Error corregido (25 de octubre):** en *Duelo fuera de la posición* `CB_005` del central, el indicador de amarillas usaba una columna del export que guarda el **minuto** de la tarjeta, no el número de tarjetas. Castigaba más una amarilla vista al final del partido. Ya usa el conteo.
- **Export de liga entera: hoy es la base de Wyscout.** Wyscout permite exportar una liga completa de una vez, y cada columna se comprobó contra el export jugador por jugador: coinciden. Desde el 31 de octubre, Wyscout sale de los exports de liga que preparó Diego para las siete ligas del alcance (Ecuador A y B, Uruguay, Colombia, Panamá, Venezuela y Argentina 2.ª). Tres cosas que conviene saber:
  - **Cubren los últimos 12 meses**, no la temporada 2026.
  - **Les faltan 16 columnas** que usamos: despejes, balones perdidos y recuperados, entradas logradas, duelos por balón perdido, acciones totales y logradas, asistencias a tiro, fueras de juego, saques de meta y paradas de reflejos. **Se quitan solo los indicadores que las usan** y cada criterio se calcula con los que quedan. Solo se caen entero los dos de despejes orientados (`CB_006`, `FB_008`).
  - **Por debajo de 400 minutos** (45 en Panamá y Argentina 2.ª) no traen ninguna métrica, y esos jugadores no se puntúan.
- **Criterios que quedan más débiles en Wyscout por las columnas que faltan** (a revisar con usted):
  - *Equilibrio defensa-ataque* `DM_002` (15 %) queda solo con **interceptaciones**: pierde recuperaciones y duelos tras pérdida, que son lo que el criterio busca.
  - *Defensa de área* `CB_001`, *Duelo en la posición* `CB_004` (23 %) y la orientación del lateral `FB_001` y `FB_004` quedan **con los mismos cuatro indicadores** (duelos defensivos, su %, entradas e interceptaciones). En el central, defensa de área y duelo en la posición dan el mismo número.
  - Los seis criterios de **continuidad** pierden los **balones perdidos**, que eran su contrapeso: premian solo el volumen de pases.
- **Seis criterios de "continuidad en el juego"** traen en el mapeo los pases *logrados* pero no los *totales*. Sin el total no se puede calcular el % de acierto, así que va el volumen de pases logrados. Se puede corregir añadiendo `Pases` al mapeo (§6).
- **Wyscout no mide** tiro exterior, remate dentro del área, remate de cabeza ni balón parado: su export no separa los tiros por zona, ni por parte del cuerpo, ni el balón parado del juego abierto. En esos criterios solo hay lectura de SICS.

---

## 6. Decisiones que necesitamos que revise

Están ordenadas por importancia. Cada una se resuelve **editando la configuración**, sin tocar el programa.

### 6.1 Umbrales de las métricas nuevas (SICS)

| Parámetro | Valor actual | Afecta a | Pregunta |
|---|---|---|---|
| Zona "entre líneas" | campo rival, por delante del área, dentro de su ancho | `SH_004` (20 %), `TH_001` (15 %) | ¿Restringimos a los 15-20 m antes del área? Hoy da 219 recepciones por partido |
| "Fuera de la posición" del central | por delante de 30 m o fuera del ancho del área | `CB_005` (27 %) | ¿30 m es la línea correcta para un central que sale a cortar? |
| Pase progresivo | avanza ≥ 10 m | `DM_008` (7 %), `SH_010` (7 %) | ¿10 m, o una distancia relativa a dónde empieza? |
| Ventana tras centro rival | 3 s | `FB_001` (12 %) | ¿Razonable? |
| Ventana tras pérdida (contrapresión) | 5 s | `DM_002` (15 %) | ¿5 s, o menos? |
| Ventana tras duelo aéreo (segunda jugada) | 3 s | `DM_002` (15 %) | Sale escasa: ¿ampliamos? |
| Margen de "lado contrario" | 10 m pasado el centro | `WG_007` (5 %) | ¿Razonable? |

*Entre paréntesis, el peso máximo del criterio en algún perfil.*

### 6.2 Control del ritmo (`DM_008`, `SH_010`)

¿Qué es "controlar el ritmo" para el club? ¿Retener más tiempo, acelerar con pases progresivos, o saber alternar? Hoy los dos rasgos **se muestran pero no puntúan**: el score del criterio se apoya solo en el volumen de pases, de toques, de pases progresivos y de amenaza generada (xT).

### 6.3 Métricas que quedaron fuera, y por qué

| Métrica | Por qué no entra | Qué haría falta |
|---|---|---|
| **Índice de agresividad** (SICS) | Es un índice por partido, no un conteo: sumarlo en la temporada no tiene sentido | Decidir cómo se promedia (por minutos, por partido) |
| **Balón parado concedido** (SICS) | Su definición no está clara: vale 0 para todos en la muestra y no lleva jugador | Que SICS aclare qué cuenta. Mientras tanto, **el balón parado defensivo (`CB_011`, `FB_010`) se mide solo con el juego aéreo** |
| **Lanzamientos de balón parado** (SICS) | Cuentan a quien *lanza* el córner o la falta, no a quien remata | Nada: para `CB_010` (balón parado ofensivo del central) importa el rematador, y eso sí se mide (remates y goles de cabeza, aéreos ganados) |
| **Acciones decisivas** (SICS) | Definición desconocida; 0 en la muestra | Que SICS la aclare |

### 6.4 Indicadores de estilo: ¿más es mejor?

Se muestran pero no puntúan hasta que el club lo defina:

- **Arquero:** % de paradas con la mano, saques con la mano y en largo, paradas de reflejos.
- **Fueras de juego** del delantero y del 2 altura: ¿señal de que ataca el espacio, o error?
- **Faltas** del central y del delantero: ¿contundencia, o indisciplina?

### 6.5 Asimetrías del mapeo

En siete criterios el mapeo trae la métrica *lograda* sin su *total* (los seis de continuidad en Wyscout y `TH_009`, calidad técnica del 3 altura, en los dos proveedores). Proponemos **añadir los totales** para poder calcular el % de acierto. Es un cambio de mapeo y lo tiene que aprobar usted (§5.17 del documento del proyecto).

---

### 6.6 Datos que una liga no trae

| Dato | Qué pasa | Afecta a |
|---|---|---|
| **Goles provocados** (SICS) | Viene vacío en 17 de las 27 ligas (entre ellas la Serie A, Argentina, Colombia y Perú) y relleno en otras (Serie B, Uruguay Apertura, Brasil C) | `ST_008` *Generar peligro de forma individual* (10 %): en esas ligas se mide sin él. ¿Se pide a SICS o sale del criterio? |
| **Bolivia Clausura** (SICS) | Llega con medio export vacío (sin xT, toques, duelos ofensivos y defensivos ni pases del arquero) | Muchos criterios sin dato en esa liga. Conviene pedir que SICS lo revise |
| **16 columnas del export de liga** (Wyscout) | No vienen en ninguna de las siete ligas | Se miden con menos indicadores; ver §5 |
| **Jugadores con menos de 400'** (Wyscout) | El export no les da métricas (en Panamá y Argentina 2.ª el corte es 45') | No se puntúan: quedan fuera juveniles y suplentes con pocos minutos. Se puede pedir a Diego un corte más bajo |

---

## 7. Qué viene después

**Ya está hecho el primer paso de la prueba que decide si todo esto sirve:** `Informe_plantel_Cato.xlsx` tiene a los jugadores de la Cato puntuados contra toda la Serie A 2026, con SICS y Wyscout lado a lado, y una hoja con los tres criterios más altos y más bajos de cada uno. Falta lo importante: **ponerlo delante del cuerpo técnico**. Si los números no coinciden con lo que ya saben de sus jugadores, se corrigen los umbrales o el mapeo **antes** de usarlo en el mercado. Cuando lleguen los JSON, el informe se regenera con los 15 criterios que hoy faltan.

---

## Anexo · Criterio por criterio

Todos los criterios que recibieron indicadores en esta etapa, agrupados por puesto. Los 21 criterios del primer bloque ya estaban medidos y no se repiten aquí.

- Los nombres entre `comillas` son las columnas del proveedor (SICS en inglés, Wyscout en español).
- **★ marca una métrica nueva calculada por nosotros** (§4); las demás vienen del proveedor.
- *Fidelidad* es nuestra valoración de cuánto mide el dato el criterio: **mide**, **aproxima** o **no mide**.
- "Métricas del mapeo que no entran" lista las que el mapeo asignaba al criterio y se dejaron fuera, con el motivo. Ninguna se descarta en silencio.

### Arquero


#### `GK_001` · Blocaje, desvio, despeje (calidad técnica)

Peso máximo en algún perfil: **25 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| paradas_pct | `Shots on Target Saved` / `Shots on Target Suffered` (%) | más es mejor |
| goles_evitados_90 | `GK Goals Prevented` por 90' | más es mejor |
| paradas_mano_pct | `Hand Saves` / `Saves` (%) | se muestra, no puntúa |

Métricas del mapeo que no entran:

- `Foot Saves`: implícita: el reparto mano/resto ya está en paradas_mano_pct; sin receta en el JSON
- `Goals Suffered by Goalkeeper`: implícita en GK Goals Prevented = Faced xGOT − goles
- `Faced Expected Goals on Target`: implícita en GK Goals Prevented

**Wyscout** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| paradas_pct | `Paradas` / `Remates en contra` (%) | más es mejor |
| goles_evitados_90 | (`xCG` − `Goles recibidos`) por 90' | más es mejor |
| paradas_reflejos_90 | `Paradas de reflejos` por 90' | se muestra, no puntúa |
| despejes_90 | `Despejes` por 90' | más es mejor |

#### `GK_002` · Juego aéreo

Peso máximo en algún perfil: **20 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| claims_90 | `Claims` por 90' | más es mejor |
| aereos_90 | `Aerial Duels` por 90' | más es mejor |
| aereos_pct | `Aerial Duels Won` / `Aerial Duels` (%) | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| salidas_90 | `Salidas` por 90' | más es mejor |
| aereos_90 | `Duelos aéreos` por 90' | más es mejor |
| aereos_pct | `Duelos aéreos ganados` / `Duelos aéreos` (%) | más es mejor |

#### `GK_003` · 1X1

Peso máximo en algún perfil: **12 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| goles_evitados_90 | `GK Goals Prevented` por 90' | más es mejor |
| paradas_pie_90 | `Foot Saves` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Saves`: volumen de paradas: depende de cuánto le tiran; la eficacia está en GK_001
- `Faced Expected Goals on Target`: implícita en GK Goals Prevented

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| goles_evitados_90 | (`xCG` − `Goles recibidos`) por 90' | más es mejor |
| salidas_90 | `Salidas` por 90' | más es mejor |
| paradas_reflejos_90 | `Paradas de reflejos` por 90' | más es mejor |

#### `GK_004` · Juego de manos (saque, toma de decisión)

Peso máximo en algún perfil: **7 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| throws_pct | `Successful Throws` / `Throws` (%) | más es mejor |
| throws_90 | `Throws` por 90' | se muestra, no puntúa |
| saques_mano_90 | `Throwns by Hand` por 90' | se muestra, no puntúa |

Métricas del mapeo que no entran:

- `Goalkeeper Passes`: juego con el pie: ya está en GK_005
- `Successful Goalkeeper Passes`: ídem; además en la muestra es igual a Goalkeeper Passes

**Wyscout:** no lo mide (`no mide`).


#### `GK_006` · Dominio del espacio,relación con la línea (ubicación)

Peso máximo en algún perfil: **15 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| toques_fuera_area_90 | `Goalkeeper touches outside the penalty box` por 90' | más es mejor |
| toques_fuera_area_pct | `Goalkeeper touches outside the penalty box` / `Touches` (%) | más es mejor |

Métricas del mapeo que no entran:

- `Saves`: volumen de paradas: depende de cuánto le tiran; está en GK_001

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| salidas_90 | `Salidas` por 90' | más es mejor |
| despejes_90 | `Despejes` por 90' | más es mejor |

### Central


#### `CB_001` · Defensa de área

Peso máximo en algún perfil: **15 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| acciones_def_area_propia_90 | `Defensive Actions in Own Box` ★ por 90' | más es mejor |
| duelos_def_area_propia_90 | `Defensive Duels in Own Box` ★ por 90' | más es mejor |
| duelos_def_area_propia_pct | `Defensive Duels Won in Own Box` ★ / `Defensive Duels in Own Box` ★ (%) | más es mejor |

Métricas del mapeo que no entran:

- `Defensive Duels`: sustituida por su versión dentro del área propia; el total sin zona está en CB_004 / FB_005
- `Defensive Duels Won`: ídem
- `Tackles`: ídem
- `Tackles Won`: ídem
- `Ball Recoveries`: incluida, dentro del área, en Defensive Actions in Own Box

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_def_90 | `Duelos defensivos` por 90' | más es mejor |
| duelos_def_pct | `Duelos defensivos ganados` / `Duelos defensivos` (%) | más es mejor |
| entradas_90 | `Entradas a ras de suelo` por 90' | más es mejor |
| entradas_pct | `Entradas a ras de suelo logradas` / `Entradas a ras de suelo` (%) | más es mejor |
| interceptaciones_90 | `Interceptaciones` por 90' | más es mejor |
| despejes_90 | `Despejes` por 90' | más es mejor |
| recuperaciones_90 | `Balones recuperados` por 90' | más es mejor |

#### `CB_002` · Juego aéreo

Peso máximo en algún perfil: **16 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| aereos_90 | `Aerial Duels` por 90' | más es mejor |
| aereos_pct | `Aerial Duels Won` / `Aerial Duels` (%) | más es mejor |

**Wyscout** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| aereos_90 | `Duelos aéreos` por 90' | más es mejor |
| aereos_pct | `Duelos aéreos ganados` / `Duelos aéreos` (%) | más es mejor |
| despejes_90 | `Despejes` por 90' | más es mejor |

#### `CB_005` · Duelo Defensa fuera de la posición, contundente y expeditivo en el corte

Peso máximo en algún perfil: **27 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_def_fuera_90 | `Defensive Duels Out of Position` ★ por 90' | más es mejor |
| duelos_def_fuera_pct | `Defensive Duels Won Out of Position` ★ / `Defensive Duels Out of Position` ★ (%) | más es mejor |
| intercepciones_fuera_90 | `Interceptions Out of Position` ★ por 90' | más es mejor |
| faltas_90 | `Fouls` por 90' | se muestra, no puntúa |
| amarillas_90 | `Yellow Cards` por 90' | menos es mejor |

Métricas del mapeo que no entran:

- `Defensive Duels`: sustituida por su versión fuera de la posición; el total sin zona está en CB_004
- `Defensive Duels Won`: ídem
- `Tackles`: total sin zona: está en CB_004
- `Aggression Index`: índice por partido, no aditivo: falta definir cómo se agrega en la temporada
- `Decisive Actions Negative`: definición desconocida; 0 en la muestra

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_def_90 | `Duelos defensivos` por 90' | más es mejor |
| duelos_def_pct | `Duelos defensivos ganados` / `Duelos defensivos` (%) | más es mejor |
| entradas_90 | `Entradas a ras de suelo` por 90' | más es mejor |
| despejes_90 | `Despejes` por 90' | más es mejor |
| faltas_90 | `Faltas` por 90' | se muestra, no puntúa |
| amarillas_90 | `Tarjetas amarillas` por 90' | menos es mejor |

#### `CB_006` · Despejes orientados (laterales y dentro del campo)

Peso máximo en algún perfil: **2 %** · columnas del proveedor


**SICS:** no lo mide (`no mide`).


**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| despejes_90 | `Despejes` por 90' | más es mejor |

#### `CB_010` · ABP ofensivo

Peso máximo en algún perfil: **6 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| remates_cabeza_90 | `Head Shot` por 90' | más es mejor |
| goles_cabeza_90 | `Head Goals` por 90' | más es mejor |
| aereos_ganados_90 | `Aerial Duels Won` por 90' | más es mejor |
| goles_tras_corner_90 | `Goals on Open Play started from Corner` por 90' | más es mejor |
| goles_tras_falta_lateral_90 | `Goals on Open Play started from Lateral FreeKick` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Set Pieces: Corner`: cuenta al LANZADOR del ABP, no al rematador; no es lo que pide el criterio
- `Set Pieces: Central Free Kick`: ídem
- `Set Pieces: Lateral Free Kick`: ídem
- `xG`: no separa el balón parado del juego abierto

**Wyscout:** no lo mide (`no mide`).


#### `CB_011` · ABP defensivo

Peso máximo en algún perfil: **7 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| aereos_90 | `Aerial Duels` por 90' | más es mejor |
| aereos_pct | `Aerial Duels Won` / `Aerial Duels` (%) | más es mejor |

Métricas del mapeo que no entran:

- `Set Pieces Conceded: Corner`: definición sin confirmar: 0 para todos en la muestra y sin jugador en el JSON. A revisar (§5.17)
- `Set Pieces Conceded: Central Free Kick`: ídem
- `Set Pieces Conceded: Lateral Free Kick`: ídem

**Wyscout:** no lo mide (`no mide`).


#### `CB_012` · Continuidad en el juego

Peso máximo en algún perfil: **2 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| perdidas_90 | `Lost Possessions` por 90' | menos es mejor |
| pases_recibidos_90 | `Passes Received` por 90' | más es mejor |
| xt_pases_90 | `xT from passes` por 90' | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Pases` por 90' | más es mejor |
| pase_pct | `Pases logrados` / `Pases` (%) | más es mejor |
| perdidas_90 | `Balones perdidos` por 90' | menos es mejor |
| pases_recibidos_90 | `Pases recibidos` por 90' | más es mejor |

### Lateral


#### `FB_001` · Orientación en balones laterales como próximo

Peso máximo en algún perfil: **12 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| acciones_tras_centro_90 | `Defensive Actions after Opponent Cross` ★ por 90' | más es mejor |
| duelos_tras_centro_90 | `Defensive Duels after Opponent Cross` ★ por 90' | más es mejor |
| duelos_tras_centro_pct | `Defensive Duels Won after Opponent Cross` ★ / `Defensive Duels after Opponent Cross` ★ (%) | más es mejor |

Métricas del mapeo que no entran:

- `Defensive Duels`: sin el contexto del centro rival: está en FB_005
- `Defensive Duels Won`: ídem
- `Tackles`: ídem
- `Ball Recoveries`: incluida, tras centro rival, en Defensive Actions after Opponent Cross

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_def_90 | `Duelos defensivos` por 90' | más es mejor |
| duelos_def_pct | `Duelos defensivos ganados` / `Duelos defensivos` (%) | más es mejor |
| entradas_90 | `Entradas a ras de suelo` por 90' | más es mejor |
| interceptaciones_90 | `Interceptaciones` por 90' | más es mejor |
| despejes_90 | `Despejes` por 90' | más es mejor |
| recuperaciones_90 | `Balones recuperados` por 90' | más es mejor |

#### `FB_004` · Defensa de área, orientacion y marcaje

Peso máximo en algún perfil: **10 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| acciones_def_area_propia_90 | `Defensive Actions in Own Box` ★ por 90' | más es mejor |
| duelos_def_area_propia_90 | `Defensive Duels in Own Box` ★ por 90' | más es mejor |
| duelos_def_area_propia_pct | `Defensive Duels Won in Own Box` ★ / `Defensive Duels in Own Box` ★ (%) | más es mejor |

Métricas del mapeo que no entran:

- `Defensive Duels`: sustituida por su versión dentro del área propia; el total sin zona está en CB_004 / FB_005
- `Defensive Duels Won`: ídem
- `Tackles`: ídem
- `Tackles Won`: ídem
- `Ball Recoveries`: incluida, dentro del área, en Defensive Actions in Own Box

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_def_90 | `Duelos defensivos` por 90' | más es mejor |
| duelos_def_pct | `Duelos defensivos ganados` / `Duelos defensivos` (%) | más es mejor |
| entradas_90 | `Entradas a ras de suelo` por 90' | más es mejor |
| interceptaciones_90 | `Interceptaciones` por 90' | más es mejor |
| despejes_90 | `Despejes` por 90' | más es mejor |
| recuperaciones_90 | `Balones recuperados` por 90' | más es mejor |

#### `FB_007` · Relación con su extremo e interior

Peso máximo en algún perfil: **6 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| conexiones_carril_90 | `Same Lane Connections` ★ por 90' | más es mejor |
| paredes_90 | `One-Two` por 90' | más es mejor |
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| pases_recibidos_90 | `Passes Received` por 90' | más es mejor |
| xt_pases_90 | `xT from passes` por 90' | más es mejor |
| third_passes_90 | `Third Passes` por 90' | más es mejor |

**Wyscout:** no lo mide (`no mide`).


#### `FB_008` · Despejes orientados (laterales y dentro del campo)

Peso máximo en algún perfil: **2 %** · columnas del proveedor


**SICS:** no lo mide (`no mide`).


**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| despejes_90 | `Despejes` por 90' | más es mejor |

#### `FB_009` · Defensa de pared

Peso máximo en algún perfil: **5 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| acciones_tras_pared_90 | `Defensive Actions after Opponent One-Two` ★ por 90' | más es mejor |

Métricas del mapeo que no entran:

- `One-Two`: son las paredes PROPIAS, no las del rival que hay que defender
- `Defensive Duels`: sin el contexto de la pared rival: está en FB_005
- `Tackles`: ídem
- `Ball Recoveries`: incluida, tras pared rival, en Defensive Actions after Opponent One-Two

**Wyscout:** no lo mide (`no mide`).


#### `FB_010` · ABP Defensivo

Peso máximo en algún perfil: **8 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| aereos_90 | `Aerial Duels` por 90' | más es mejor |
| aereos_pct | `Aerial Duels Won` / `Aerial Duels` (%) | más es mejor |

Métricas del mapeo que no entran:

- `Set Pieces Conceded: Corner`: definición sin confirmar: 0 para todos en la muestra y sin jugador en el JSON. A revisar (§5.17)
- `Set Pieces Conceded: Lateral Free Kick`: ídem

**Wyscout:** no lo mide (`no mide`).


#### `FB_011` · Con recorrido (Jugar desde el sitio)

Peso máximo en algún perfil: **9 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| regates_90 | `Dribbling` por 90' | más es mejor |
| regate_pct | `Successful Dribbling` / `Dribbling` (%) | más es mejor |
| xt_conduccion_90 | `xT from carries` por 90' | más es mejor |
| toques_ultimo_tercio_90 | `Touches in the offensive third` por 90' | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| carreras_profundidad_90 | `Carreras en profundidad` por 90' | más es mejor |
| regates_90 | `Regates` por 90' | más es mejor |
| regate_pct | `Regates logrados` / `Regates` (%) | más es mejor |
| pases_adelante_90 | `Pases hacia adelante` por 90' | más es mejor |

#### `FB_014` · Pase bajo presión

Peso máximo en algún perfil: **5 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_bajo_presion_90 | `Passes under Pressure` ★ por 90' | más es mejor |
| pase_bajo_presion_pct | `Accurate Passes under Pressure` ★ / `Passes under Pressure` ★ (%) | más es mejor |
| perdidas_campo_propio_90 | `Lost Possessions in Defensive Half` por 90' | menos es mejor |

Métricas del mapeo que no entran:

- `Passes`: sustituida por su versión bajo presión
- `Accurate Passes`: ídem
- `xT from passes`: sin separar bajo presión: está en FB_015

**Wyscout:** no lo mide (`no mide`).


#### `FB_015` · Continuidad en el juego

Peso máximo en algún perfil: **2 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| perdidas_90 | `Lost Possessions` por 90' | menos es mejor |
| pases_recibidos_90 | `Passes Received` por 90' | más es mejor |
| xt_pases_90 | `xT from passes` por 90' | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_logrados_90 | `Pases logrados` por 90' | más es mejor |
| perdidas_90 | `Balones perdidos` por 90' | menos es mejor |
| pases_recibidos_90 | `Pases recibidos` por 90' | más es mejor |

### Mediocentro


#### `DM_002` · Equilibrio defensa ataque (ajustes para equilibrar equipo ante posibles descompensaciones, 2ªs jugadas)

Peso máximo en algún perfil: **15 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| segundas_jugadas_90 | `Second Ball Recoveries` ★ por 90' | más es mejor |
| duelos_tras_perdida_90 | `Duels after Team Loss` ★ por 90' | más es mejor |
| recuperaciones_tras_perdida_90 | `Recoveries after Team Loss` ★ por 90' | más es mejor |
| recuperaciones_90 | `Ball Recoveries` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Duels Won`: sin el contexto de la disputa: sustituida por duelos tras pérdida
- `Decisive Actions Positive`: definición desconocida; 0 en la muestra
- `Decisive Actions Negative`: ídem

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recuperaciones_90 | `Balones recuperados` por 90' | más es mejor |
| duelos_tras_perdida_90 | `Duelos por balón perdido` por 90' | más es mejor |
| duelos_tras_perdida_pct | `Duelos por balón perdido ganados` / `Duelos por balón perdido` (%) | más es mejor |
| interceptaciones_90 | `Interceptaciones` por 90' | más es mejor |

#### `DM_006` · Tiro exterior

Peso máximo en algún perfil: **10 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| tiros_ext_90 | `Shots from Outside the Box` por 90' | más es mejor |
| tiros_ext_puerta_pct | `Shots on Target from Outside the Box` / `Shots from Outside the Box` (%) | más es mejor |
| goles_ext_pct | `Shots Goal from Outside The Box` / `Shots from Outside the Box` (%) | más es mejor |

Métricas del mapeo que no entran:

- `xG`: no separa por zona: mezcla tiros de dentro y de fuera del área
- `Shot Quality`: ídem

**Wyscout:** no lo mide (`no mide`).


#### `DM_008` · Control del ritmo de juego

Peso máximo en algún perfil: **7 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| retencion_media_s | `Retention Seconds` ★ / `Receptions followed by Pass` ★ | se muestra, no puntúa |
| progresivos_pct | `Progressive Passes` ★ / `Passes` (%) | se muestra, no puntúa |
| progresivos_90 | `Progressive Passes` ★ por 90' | más es mejor |
| pases_90 | `Passes` por 90' | más es mejor |
| toques_90 | `Touches` por 90' | más es mejor |
| xt_pases_90 | `xT from passes` por 90' | más es mejor |

**Wyscout:** no lo mide (`no mide`).


#### `DM_009` · Continuidad en el juego

Peso máximo en algún perfil: **2 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| perdidas_90 | `Lost Possessions` por 90' | menos es mejor |
| pases_recibidos_90 | `Passes Received` por 90' | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_logrados_90 | `Pases logrados` por 90' | más es mejor |
| perdidas_90 | `Balones perdidos` por 90' | menos es mejor |
| pases_recibidos_90 | `Pases recibidos` por 90' | más es mejor |

### 2 altura


#### `SH_001` · Presión tras pérdida, evitar progresión

Peso máximo en algún perfil: **7 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recuperaciones_90 | `Ball Recoveries` por 90' | más es mejor |
| recuperaciones_altas_90 | `Ball Recoveries in Offensive Half` por 90' | más es mejor |
| recuperaciones_altas_pct | `Ball Recoveries in Offensive Half` / `Ball Recoveries` (%) | más es mejor |
| duelos_def_90 | `Defensive Duels` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Aggression Index`: índice por partido, no aditivo: falta definir cómo se agrega en la temporada

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recuperaciones_90 | `Balones recuperados` por 90' | más es mejor |
| recuperaciones_altas_90 | `Balones recuperados en mitad adv.` por 90' | más es mejor |
| recuperaciones_altas_pct | `Balones recuperados en mitad adv.` / `Balones recuperados` (%) | más es mejor |
| duelos_def_90 | `Duelos defensivos` por 90' | más es mejor |
| duelos_def_pct | `Duelos defensivos ganados` / `Duelos defensivos` (%) | más es mejor |
| interceptaciones_90 | `Interceptaciones` por 90' | más es mejor |

#### `SH_004` · Ubicación sin balon, saber jugar entre líneas(Perfilarse para jugar hacia delante)

Peso máximo en algún perfil: **20 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recepciones_entre_lineas_90 | `Receptions between Lines` ★ por 90' | más es mejor |
| recepciones_entre_lineas_pct | `Receptions between Lines` ★ / `Passes Received` (%) | más es mejor |
| entre_lineas_adelante_pct | `Receptions between Lines then Forward` ★ / `Receptions between Lines` ★ (%) | más es mejor |
| killer_recibidos_90 | `Killer Passes Received` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Touches in the offensive third`: zona más amplia que entre líneas: sustituida por recepciones entre líneas
- `xT from passes`: mide el pase que da, no dónde recibe

**Wyscout:** no lo mide (`no mide`).


#### `SH_005` · Juego al espacio (no solo al pie), verticalidad

Peso máximo en algún perfil: **15 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recibidos_area_90 | `Passes Received in the Box` por 90' | más es mejor |
| toques_ultimo_tercio_90 | `Touches in the offensive third` por 90' | más es mejor |
| xt_90 | `xT` por 90' | más es mejor |
| killer_recibidos_90 | `Killer Passes Received` por 90' | más es mejor |

**Wyscout** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| carreras_profundidad_90 | `Carreras en profundidad` por 90' | más es mejor |
| pases_profundidad_90 | `Pases en profundidad` por 90' | más es mejor |
| pase_profundidad_pct | `Pases en profundidad logrados` / `Pases en profundidad` (%) | más es mejor |
| toques_area_90 | `Toques en el área de penalti` por 90' | más es mejor |

#### `SH_006` · Llegada a área (Entrada 2ª línea)

Peso máximo en algún perfil: **10 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| toques_area_90 | `Touches in opposite box` por 90' | más es mejor |
| recibidos_area_90 | `Passes Received in the Box` por 90' | más es mejor |
| tiros_area_90 | `Shots from Inside the Box` por 90' | más es mejor |
| xg_90 | `xG` por 90' | más es mejor |
| tiros_90 | `Shots` por 90' | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| toques_area_90 | `Toques en el área de penalti` por 90' | más es mejor |
| tiros_90 | `Tiros` por 90' | más es mejor |
| xg_90 | `xG` por 90' | más es mejor |
| carreras_profundidad_90 | `Carreras en profundidad` por 90' | más es mejor |

#### `SH_007` · Tiro exterior

Peso máximo en algún perfil: **10 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| tiros_ext_90 | `Shots from Outside the Box` por 90' | más es mejor |
| tiros_ext_puerta_pct | `Shots on Target from Outside the Box` / `Shots from Outside the Box` (%) | más es mejor |
| goles_ext_pct | `Shots Goal from Outside The Box` / `Shots from Outside the Box` (%) | más es mejor |

Métricas del mapeo que no entran:

- `xG`: no separa por zona: mezcla tiros de dentro y de fuera del área
- `Shot Quality`: ídem

**Wyscout:** no lo mide (`no mide`).


#### `SH_008` · Capacidad de remate (dentro de área)

Peso máximo en algún perfil: **10 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| tiros_area_90 | `Shots from Inside the Box` por 90' | más es mejor |
| tiros_area_puerta_pct | `Shots on Target from Inside the Box` / `Shots from Inside the Box` (%) | más es mejor |
| goles_area_pct | `Shots Goal from Inside The Box` / `Shots from Inside the Box` (%) | más es mejor |
| tiros_area_chica_90 | `Shots from the Goal area` por 90' | más es mejor |
| npxg_90 | `no-penalty xG` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `xG`: sustituida por no-penalty xG, que aísla los penaltis (§4.8)
- `xGOT`: no separa por zona

**Wyscout:** no lo mide (`no mide`).


#### `SH_009` · Calidad técnica; controles, pases, golpeos, tiros

Peso máximo en algún perfil: **12 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| regates_90 | `Dribbling` por 90' | más es mejor |
| regate_pct | `Successful Dribbling` / `Dribbling` (%) | más es mejor |
| calidad_golpeo_90 | `Shot Quality` por 90' | más es mejor |
| perdidas_90 | `Lost Possessions` por 90' | menos es mejor |

Métricas del mapeo que no entran:

- `Shots`: el volumen de tiro no es calidad técnica; la calidad del golpeo va en Shot Quality

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| acciones_90 | `Acciones totales` por 90' | más es mejor |
| acciones_pct | `Acciones logradas` / `Acciones totales` (%) | más es mejor |
| pases_90 | `Pases` por 90' | más es mejor |
| pase_pct | `Pases logrados` / `Pases` (%) | más es mejor |
| regates_90 | `Regates` por 90' | más es mejor |
| regate_pct | `Regates logrados` / `Regates` (%) | más es mejor |

Métricas del mapeo que no entran:

- `Tiros`: el volumen de tiro no es calidad técnica, y Wyscout no trae calidad del golpeo

#### `SH_010` · Control del ritmo de juego

Peso máximo en algún perfil: **7 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| retencion_media_s | `Retention Seconds` ★ / `Receptions followed by Pass` ★ | se muestra, no puntúa |
| progresivos_pct | `Progressive Passes` ★ / `Passes` (%) | se muestra, no puntúa |
| progresivos_90 | `Progressive Passes` ★ por 90' | más es mejor |
| pases_90 | `Passes` por 90' | más es mejor |
| toques_90 | `Touches` por 90' | más es mejor |
| xt_pases_90 | `xT from passes` por 90' | más es mejor |

**Wyscout:** no lo mide (`no mide`).


#### `SH_002` · Continuidad en el juego

Peso máximo en algún perfil: **2 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| pases_recibidos_90 | `Passes Received` por 90' | más es mejor |
| toques_90 | `Touches` por 90' | más es mejor |
| killer_recibidos_90 | `Killer Passes Received` por 90' | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_recibidos_90 | `Pases recibidos` por 90' | más es mejor |
| pases_90 | `Pases` por 90' | más es mejor |
| pase_pct | `Pases logrados` / `Pases` (%) | más es mejor |
| acciones_90 | `Acciones totales` por 90' | más es mejor |

### 3 altura


#### `TH_001` · Ubicación sin balon en MCB, saber jugar entre líneas (perfilarse para jugar hacia delante)

Peso máximo en algún perfil: **15 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recepciones_entre_lineas_90 | `Receptions between Lines` ★ por 90' | más es mejor |
| recepciones_entre_lineas_pct | `Receptions between Lines` ★ / `Passes Received` (%) | más es mejor |
| entre_lineas_adelante_pct | `Receptions between Lines then Forward` ★ / `Receptions between Lines` ★ (%) | más es mejor |
| killer_recibidos_90 | `Killer Passes Received` por 90' | más es mejor |
| killer_recibidos_area_90 | `Killer Passes Received in the Box` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Touches in the offensive third`: zona más amplia que entre líneas: sustituida por recepciones entre líneas
- `xT from passes`: mide el pase que da, no dónde recibe

**Wyscout:** no lo mide (`no mide`).


#### `TH_002` · Juego al espacio (no solo al pie), verticalidad

Peso máximo en algún perfil: **7 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recibidos_area_90 | `Passes Received in the Box` por 90' | más es mejor |
| toques_ultimo_tercio_90 | `Touches in the offensive third` por 90' | más es mejor |
| xt_90 | `xT` por 90' | más es mejor |

**Wyscout** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| carreras_profundidad_90 | `Carreras en profundidad` por 90' | más es mejor |
| pases_profundidad_90 | `Pases en profundidad` por 90' | más es mejor |
| toques_area_90 | `Toques en el área de penalti` por 90' | más es mejor |

#### `TH_005` · Tiro exterior

Peso máximo en algún perfil: **12 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| tiros_ext_90 | `Shots from Outside the Box` por 90' | más es mejor |
| tiros_ext_puerta_pct | `Shots on Target from Outside the Box` / `Shots from Outside the Box` (%) | más es mejor |

Métricas del mapeo que no entran:

- `xG`: no separa por zona: mezcla tiros de dentro y de fuera del área
- `Shot Quality`: ídem

**Wyscout:** no lo mide (`no mide`).


#### `TH_006` · Capacidad de remate (dentro de área)

Peso máximo en algún perfil: **7 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| tiros_area_90 | `Shots from Inside the Box` por 90' | más es mejor |
| tiros_area_puerta_pct | `Shots on Target from Inside the Box` / `Shots from Inside the Box` (%) | más es mejor |
| goles_area_pct | `Shots Goal from Inside The Box` / `Shots from Inside the Box` (%) | más es mejor |
| npxg_90 | `no-penalty xG` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `xGOT`: no separa por zona

**Wyscout:** no lo mide (`no mide`).


#### `TH_009` · Calidad técnica; controles, pases, golpeos, tiros

Peso máximo en algún perfil: **7 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| regates_logrados_90 | `Successful Dribbling` por 90' | más es mejor |
| calidad_golpeo_90 | `Shot Quality` por 90' | más es mejor |
| perdidas_90 | `Lost Possessions` por 90' | menos es mejor |

Métricas del mapeo que no entran:

- `Shots`: el volumen de tiro no es calidad técnica; la calidad del golpeo va en Shot Quality

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| acciones_90 | `Acciones totales` por 90' | más es mejor |
| acciones_pct | `Acciones logradas` / `Acciones totales` (%) | más es mejor |
| pases_logrados_90 | `Pases logrados` por 90' | más es mejor |
| regates_logrados_90 | `Regates logrados` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Tiros`: el volumen de tiro no es calidad técnica, y Wyscout no trae calidad del golpeo

#### `TH_010` · Control del ritmo de juego, acelerar en metros finales

Peso máximo en algún perfil: **5 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| xt_90 | `xT` por 90' | más es mejor |
| killer_passes_90 | `Killer Passes` por 90' | más es mejor |
| toques_ultimo_tercio_90 | `Touches in the offensive third` por 90' | más es mejor |
| xa_90 | `xA` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `xT from passes`: parte de xT, que ya está entero
- `xT from carries`: parte de xT, que ya está entero

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_adelante_90 | `Pases hacia adelante` por 90' | más es mejor |
| pases_al_area_90 | `Pases hacia el área de penalti` por 90' | más es mejor |
| regates_90 | `Regates` por 90' | más es mejor |
| xa_90 | `xA` por 90' | más es mejor |

#### `TH_011` · Presión tras pérdida, evitar progresión

Peso máximo en algún perfil: **5 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recuperaciones_90 | `Ball Recoveries` por 90' | más es mejor |
| recuperaciones_altas_90 | `Ball Recoveries in Offensive Half` por 90' | más es mejor |
| recuperaciones_altas_pct | `Ball Recoveries in Offensive Half` / `Ball Recoveries` (%) | más es mejor |
| duelos_def_90 | `Defensive Duels` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Aggression Index`: índice por partido, no aditivo: falta definir cómo se agrega en la temporada

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recuperaciones_altas_90 | `Balones recuperados en mitad adv.` por 90' | más es mejor |
| duelos_def_90 | `Duelos defensivos` por 90' | más es mejor |
| duelos_def_pct | `Duelos defensivos ganados` / `Duelos defensivos` (%) | más es mejor |

#### `TH_013` · Continuidad en el juego

Peso máximo en algún perfil: **2 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| perdidas_90 | `Lost Possessions` por 90' | menos es mejor |
| pases_recibidos_90 | `Passes Received` por 90' | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_logrados_90 | `Pases logrados` por 90' | más es mejor |
| perdidas_90 | `Balones perdidos` por 90' | menos es mejor |
| pases_recibidos_90 | `Pases recibidos` por 90' | más es mejor |

### Extremo


#### `WG_003` · Juego interior (capacidad de asociarse por dentro)

Peso máximo en algún perfil: **19 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_carril_interior_90 | `Passes from Inside Lane` ★ por 90' | más es mejor |
| pase_carril_interior_pct | `Accurate Passes from Inside Lane` ★ / `Passes from Inside Lane` ★ (%) | más es mejor |
| recepciones_carril_interior_90 | `Receptions in Inside Lane` ★ por 90' | más es mejor |
| paredes_90 | `One-Two` por 90' | más es mejor |
| killer_passes_90 | `Killer Passes` por 90' | más es mejor |
| xt_pases_90 | `xT from passes` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Accurate Passes`: sustituida por su versión desde el carril interior
- `Touches in the offensive half`: sin carril: sustituida por recepciones en carril interior

**Wyscout:** no lo mide (`no mide`).


#### `WG_007` · Llegada a área desde lado contrario (intencion, ubicación y continuidad)

Peso máximo en algún perfil: **5 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recepciones_area_lado_contrario_90 | `Box Receptions from Far Side` ★ por 90' | más es mejor |
| toques_area_90 | `Touches in opposite box` por 90' | más es mejor |
| tiros_area_90 | `Shots from Inside the Box` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Passes Received in the Box`: sin lado: sustituida por la versión desde el lado contrario

**Wyscout:** no lo mide (`no mide`).


#### `WG_009` · Presión tras pérdida, evitar progresión

Peso máximo en algún perfil: **12 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recuperaciones_90 | `Ball Recoveries` por 90' | más es mejor |
| recuperaciones_altas_90 | `Ball Recoveries in Offensive Half` por 90' | más es mejor |
| recuperaciones_altas_pct | `Ball Recoveries in Offensive Half` / `Ball Recoveries` (%) | más es mejor |
| duelos_def_90 | `Defensive Duels` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Aggression Index`: índice por partido, no aditivo: falta definir cómo se agrega en la temporada

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recuperaciones_altas_90 | `Balones recuperados en mitad adv.` por 90' | más es mejor |
| duelos_def_90 | `Duelos defensivos` por 90' | más es mejor |
| duelos_def_pct | `Duelos defensivos ganados` / `Duelos defensivos` (%) | más es mejor |

#### `WG_012` · Continuidad en el juego

Peso máximo en algún perfil: **2 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| perdidas_90 | `Lost Possessions` por 90' | menos es mejor |
| pases_recibidos_90 | `Passes Received` por 90' | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_logrados_90 | `Pases logrados` por 90' | más es mejor |
| perdidas_90 | `Balones perdidos` por 90' | menos es mejor |
| pases_recibidos_90 | `Pases recibidos` por 90' | más es mejor |

### Delantero


#### `ST_001` · Dar salida, juego de espaldas

Peso máximo en algún perfil: **15 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_of_90 | `Offensive Duels` por 90' | más es mejor |
| duelos_of_pct | `Offensive Duels Won` / `Offensive Duels` (%) | más es mejor |
| pases_recibidos_90 | `Passes Received` por 90' | más es mejor |
| faltas_recibidas_90 | `Fouls Suffered` por 90' | más es mejor |
| paredes_90 | `One-Two` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Duels Won on Foul`: en la muestra coincide con Fouls Suffered en los 12 jugadores: ya está en faltas_recibidas_90

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_of_90 | `Duelos ofensivos` por 90' | más es mejor |
| duelos_of_pct | `Duelos ofensivos ganados` / `Duelos ofensivos` (%) | más es mejor |
| pases_recibidos_90 | `Pases recibidos` por 90' | más es mejor |
| faltas_recibidas_90 | `Faltas recibidas` por 90' | más es mejor |

#### `ST_003` · Juego asociativo

Peso máximo en algún perfil: **17 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| pases_recibidos_90 | `Passes Received` por 90' | más es mejor |
| paredes_90 | `One-Two` por 90' | más es mejor |
| killer_passes_90 | `Killer Passes` por 90' | más es mejor |
| third_passes_90 | `Third Passes` por 90' | más es mejor |
| xt_pases_90 | `xT from passes` por 90' | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Pases` por 90' | más es mejor |
| pase_pct | `Pases logrados` / `Pases` (%) | más es mejor |
| asistencias_tiro_90 | `Asistencias a tiro` por 90' | más es mejor |
| pases_recibidos_90 | `Pases recibidos` por 90' | más es mejor |

#### `ST_004` · Juego al espacio

Peso máximo en algún perfil: **12 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| recibidos_area_90 | `Passes Received in the Box` por 90' | más es mejor |
| toques_area_90 | `Touches in opposite box` por 90' | más es mejor |
| xt_90 | `xT` por 90' | más es mejor |
| fueras_de_juego_90 | `Offsides` por 90' | se muestra, no puntúa |

**Wyscout** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| carreras_profundidad_90 | `Carreras en profundidad` por 90' | más es mejor |
| pases_profundidad_90 | `Pases en profundidad` por 90' | más es mejor |
| fueras_de_juego_90 | `Fuera de juego` por 90' | se muestra, no puntúa |
| toques_area_90 | `Toques en el área de penalti` por 90' | más es mejor |

#### `ST_005` · Toma de decisión en área

Peso máximo en algún perfil: **7 %** · métricas nuevas en SICS


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| acciones_area_90 | `Actions in Opposite Box` ★ por 90' | más es mejor |
| acciones_area_productivas_pct | `Productive Actions in Opposite Box` ★ / `Actions in Opposite Box` ★ (%) | más es mejor |
| perdidas_area_pct | `Losses in Opposite Box` ★ / `Actions in Opposite Box` ★ (%) | menos es mejor |

Métricas del mapeo que no entran:

- `Shots from Inside the Box`: incluida en Productive Actions in Opposite Box
- `Killer Passes in the Box`: ídem
- `Assists in the Box`: ídem
- `Accurate Passes in the Box`: mide pases HACIA el área, no la decisión dentro de ella
- `Lost Possessions`: sin zona: sustituida por pérdidas en el área rival

**Wyscout:** no lo mide (`no mide`).


#### `ST_007` · Remate de cabeza

Peso máximo en algún perfil: **12 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| remates_cabeza_90 | `Head Shot` por 90' | más es mejor |
| conversion_cabeza_pct | `Head Goals` / `Head Shot` (%) | más es mejor |

Métricas del mapeo que no entran:

- `xG`: no separa los remates de cabeza

**Wyscout:** no lo mide (`no mide`).


#### `ST_009` · Presencia defensiva

Peso máximo en algún perfil: **5 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_def_90 | `Defensive Duels` por 90' | más es mejor |
| duelos_def_pct | `Defensive Duels Won` / `Defensive Duels` (%) | más es mejor |
| recuperaciones_altas_90 | `Ball Recoveries in Offensive Half` por 90' | más es mejor |
| recuperaciones_90 | `Ball Recoveries` por 90' | más es mejor |
| faltas_90 | `Fouls` por 90' | se muestra, no puntúa |

Métricas del mapeo que no entran:

- `Aggression Index`: índice por partido, no aditivo: falta definir cómo se agrega en la temporada

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_def_90 | `Duelos defensivos` por 90' | más es mejor |
| duelos_def_pct | `Duelos defensivos ganados` / `Duelos defensivos` (%) | más es mejor |
| recuperaciones_altas_90 | `Balones recuperados en mitad adv.` por 90' | más es mejor |
| interceptaciones_90 | `Interceptaciones` por 90' | más es mejor |
| faltas_90 | `Faltas` por 90' | se muestra, no puntúa |

#### `ST_012` · Difícil de superar

Peso máximo en algún perfil: **2 %** · columnas del proveedor


**SICS** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_90 | `Duels` por 90' | más es mejor |
| duelos_pct | `Duels Won` / `Duels` (%) | más es mejor |
| superado_90 | `Suffered Dribbling` por 90' | menos es mejor |
| faltas_recibidas_90 | `Fouls Suffered` por 90' | más es mejor |

Métricas del mapeo que no entran:

- `Duels Won on Foul`: en la muestra coincide con Fouls Suffered en los 12 jugadores: ya está en faltas_recibidas_90

**Wyscout** (fidelidad: mide)

| Indicador | Cálculo | Sentido |
|---|---|---|
| duelos_90 | `Duelos` por 90' | más es mejor |
| duelos_pct | `Duelos ganados` / `Duelos` (%) | más es mejor |
| faltas_recibidas_90 | `Faltas recibidas` por 90' | más es mejor |

#### `ST_013` · Continuidad en el juego

Peso máximo en algún perfil: **2 %** · columnas del proveedor


**SICS** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_90 | `Passes` por 90' | más es mejor |
| pase_pct | `Accurate Passes` / `Passes` (%) | más es mejor |
| perdidas_90 | `Lost Possessions` por 90' | menos es mejor |
| pases_recibidos_90 | `Passes Received` por 90' | más es mejor |
| paredes_90 | `One-Two` por 90' | más es mejor |

**Wyscout** (fidelidad: aproxima)

| Indicador | Cálculo | Sentido |
|---|---|---|
| pases_logrados_90 | `Pases logrados` por 90' | más es mejor |
| perdidas_90 | `Balones perdidos` por 90' | menos es mejor |
| pases_recibidos_90 | `Pases recibidos` por 90' | más es mejor |
