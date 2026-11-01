<!-- CUERPO del documento para el gerente deportivo. Se edita a mano.
     analysis/gen_doc_metricas.py rellena los {{marcadores}} desde config/ y añade el
     anexo criterio por criterio → analysis/Metricas_nuevas_y_decisiones.md -->

# Cómo se miden los criterios con datos: métricas nuevas y decisiones

**Para:** gerente deportivo, CD Universidad Católica
**Proyecto:** UC Scout · **Generado:** {{fecha}}
**Configuración de referencia:** `config/indicadores_sics.yaml`, `config/indicadores_wyscout.yaml` y `config/derivadas_sics.yaml` · huella de `config/`: `{{version_config}}`

---

## 1. Para qué es este documento

El sistema ya calcula un score para **todos los criterios que el dato de eventos puede medir**: {{criterios_sics}} de los {{total_criterios}} con SICS y {{criterios_wyscout}} con Wyscout. Para llegar ahí hubo que tomar decisiones sobre **qué número representa cada criterio**, y varias de esas decisiones son del club, no técnicas.

Este documento explica, en este orden:

1. cómo se pasa de un dato a un score (§2);
2. qué hay de nuevo con SICS: conteos sacados del JSON y **{{n_derivadas}} métricas nuevas calculadas a partir de las coordenadas y los tiempos** (§3 y §4);
3. qué se hizo con Wyscout y por qué no tiene métricas nuevas (§5);
4. **las decisiones que necesitamos que revise** (§6). Es la sección importante.
5. Al final, un anexo con todos los criterios afectados, indicador por indicador.

> **Lo más importante:** las {{n_derivadas}} métricas nuevas de SICS **son una propuesta nuestra**. Ningún proveedor las entrega y no hay contra qué verificarlas. Sus umbrales —cuántos metros, cuántos segundos— los elegimos nosotros. Están en un archivo de configuración y **se cambian sin tocar el programa**. Por eso necesitamos su criterio.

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

**Estado a {{fecha}}.** Ya hay datos reales de **liga entera**: el CSV de temporada de SICS de 27 ligas y temporadas de 14 países, con todos los jugadores de cada liga. Es la base del score. Los **JSON de partido** todavía no han llegado, y son los que alimentan las {{n_derivadas}} métricas nuevas de la §4.

Mientras falten, **los 15 criterios de zona y secuencia salen sin dato para todos** y su peso se reparte entre los demás (§2). Algunos pesan mucho en los perfiles del club: *Duelo fuera de la posición* `CB_005` ({{peso:CB_005}}), *Ubicación entre líneas* `SH_004` ({{peso:SH_004}}) y `TH_001` ({{peso:TH_001}}), *Juego interior* `WG_003` ({{peso:WG_003}}), *Equilibrio defensa-ataque* `DM_002` ({{peso:DM_002}}). Hoy esos criterios no cuentan, y los perfiles que más los pesan se ordenan solo por el resto. Es la razón principal para pedir los JSON.

Dos detalles del CSV que conviene saber:

- La columna que la interfaz en español de SICS llama **"Despejes" son en realidad las salidas del arquero** (*Claims* en inglés): solo la tienen los porteros. SICS sigue sin despejes, y por eso los despejes orientados (`CB_006`, `FB_008`) solo los mide Wyscout.
- SICS **no distingue al interior (2.ª altura) del pivote**: los dos llegan como "mediocentro defensivo" y hoy se comparan juntos, como Mediocentro.

### 3.1 Conteos que se sacan del JSON

SICS entrega dos archivos por partido: un **CSV con totales por jugador**, que en la muestra trae solo a 12 jugadores de la Cato, y un **JSON con cada evento del partido**, de los dos equipos. Siempre que podemos, contamos desde el JSON, porque así hay dato de los rivales y de todos los jugadores.

Para cada columna del CSV escribimos una **receta**: qué eventos del JSON la reproducen. Después la comparamos con el CSV jugador por jugador:

- si coincide en todos y hay evidencia suficiente, se usa el JSON (**{{recetas_verificadas}} columnas**);
- si coincide pero con poca evidencia —típicamente datos de arquero, donde solo hay uno por equipo—, se sigue usando el CSV hasta tener más partidos (**{{recetas_coherentes}} columnas**);
- **ninguna receta falla.**

Recetas nuevas en esta etapa: paradas totales y con la mano, tiros a puerta recibidos y atajados, goles recibidos por el arquero, saques con la mano, duelos ganados con falta recibida, y goles por zona y de cabeza.

**Hallazgo:** cuando un tiro rival es bloqueado por un defensor, SICS lo asigna **al defensor que lo bloquea, no al arquero**. Hubo que excluir los bloqueados para que los "tiros a puerta recibidos" del arquero coincidan con el CSV.

---

## 4. SICS · las {{n_derivadas}} métricas nuevas

Hay 15 criterios cuya esencia es **dónde** o **cuándo** pasa la acción: defender el área propia, recibir entre líneas, reaccionar a la pérdida… Ningún total por partido lo distingue. Un "duelos defensivos" sin zona mide lo mismo para *Defensa de área* que para *Duelo en la posición*, y el ranking no podría separarlos.

El JSON sí trae la **coordenada** y el **momento** de cada acción. Con eso calculamos {{n_derivadas}} métricas nuevas.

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
- Duelos defensivos e intercepciones **por delante de los [{{central_fuera_x}} m] desde su portería, o fuera del ancho del área**. Es el central que sale a cortar.
- El % de esos duelos que gana.
- Se suman faltas (estilo, no puntúa) y amarillas (menos es mejor).

**Orientación ante el centro rival — `FB_001` Lateral**
- Acciones defensivas en campo propio en los **[{{tras_centro_s}} s]** siguientes a un centro del rival, y los duelos ganados en esa ventana.

**Defensa de pared — `FB_009` Lateral**
- Acciones defensivas en los **[{{tras_pared_s}} s]** siguientes a una pared del rival. *Es escasa: 8 paredes en todo el partido de muestra.*

**Pase bajo presión — `FB_014` Lateral**
- Pases dados **mientras el rival está en una fase de presión**, y su % de acierto. Se suman las pérdidas en campo propio (menos es mejor).

**Equilibrio defensa-ataque — `DM_002` Mediocentro**
- **Segundas jugadas:** recuperaciones en los **[{{tras_aereo_s}} s]** siguientes a un duelo aéreo. *Salen pocas: SICS casi nunca registra la recuperación que sigue al aéreo.*
- **Reacción a la pérdida:** duelos y recuperaciones en los **[{{tras_perdida_s}} s]** siguientes a una pérdida de su propio equipo. Es la contrapresión.

**Control del ritmo — `DM_008` Mediocentro, `SH_010` 2 altura**
- **Tiempo de retención:** segundos entre recibir y soltar el pase (se descartan los mayores de [{{retencion_max_s}} s], que son interrupciones). En la muestra, la media es de unos 3 s.
- **Pases progresivos:** pases precisos que avanzan al menos **[{{progresivo_m}} m]** hacia la portería rival.
- *Decisión pendiente (§6):* retener y acelerar son las dos caras del criterio, así que el tiempo de retención y el % de pases progresivos **se muestran pero no puntúan**.

**Ubicación entre líneas — `SH_004` 2 altura, `TH_001` 3 altura**
- **Recepciones entre líneas:** pases recibidos en campo rival, **por delante del área y dentro de su ancho**.
- De esas, el % en que el jugador **sigue hacia delante**: su siguiente acción, en menos de [{{retencion_max_s}} s], es un pase que avanza [{{progresivo_m}} m] o más, una conducción, un regate o un tiro. Es el "perfilarse para jugar hacia delante".
- *Sin datos de tracking no se sabe dónde están las líneas del rival:* "entre líneas" es una zona fija del campo. Es amplia —219 recepciones en el partido de muestra— y conviene ajustarla (§6).

**Juego interior — `WG_003` Extremo**
- Pases dados y recibidos en campo rival **dentro del ancho del área** (carril interior), y su % de acierto.

**Llegada desde el lado contrario — `WG_007` Extremo**
- Pases recibidos **en el área rival** que salen del **lado opuesto** al lado habitual del jugador, al menos **[{{lado_margen_m}} m]** pasado el centro. El lado habitual es la mediana de la posición lateral de sus acciones en el partido.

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

Con esta etapa **Wyscout queda completo: los {{criterios_wyscout}} criterios que puede medir tienen indicadores**. Diferencias con SICS que conviene conocer:

- **Defensa de área, duelo fuera de la posición y orientación ante el centro** (`CB_001`, `CB_005`, `FB_001`, `FB_004`) se miden en Wyscout con **totales sin zona**: duelos, intercepciones, despejes. Es todo lo que Wyscout tiene para esos criterios, y **nunca va a poder separarlos por zona**. En SICS sí se separan.
- **Wyscout sí trae despejes**, que SICS no tiene. Por eso los dos criterios de **despejes orientados** (`CB_006`, `FB_008`) solo se miden con Wyscout.
- **Goles evitados por el arquero** = goles esperados en contra (`xCG`) − goles recibidos, por 90'.
- **Error corregido (25 de octubre):** en *Duelo fuera de la posición* `CB_005` del central, el indicador de amarillas usaba una columna del export que guarda el **minuto** de la tarjeta, no el número de tarjetas. Castigaba más una amarilla vista al final del partido. Ya usa el conteo.
- **Export de liga entera: hoy es la base de Wyscout.** Wyscout permite exportar una liga completa de una vez, y cada columna se comprobó contra el export jugador por jugador: coinciden. Desde el 31 de octubre, Wyscout sale de los exports de liga que preparó Diego para las siete ligas del alcance (Ecuador A y B, Uruguay, Colombia, Panamá, Venezuela y Argentina 2.ª). Tres cosas que conviene saber:
  - **Cubren los últimos 12 meses**, no la temporada 2026.
  - **Les faltan 16 columnas** que usamos: despejes, balones perdidos y recuperados, entradas logradas, duelos por balón perdido, acciones totales y logradas, asistencias a tiro, fueras de juego, saques de meta y paradas de reflejos. **Se quitan solo los indicadores que las usan** y cada criterio se calcula con los que quedan. Solo se caen entero los dos de despejes orientados (`CB_006`, `FB_008`).
  - **Por debajo de 400 minutos** (45 en Panamá y Argentina 2.ª) no traen ninguna métrica, y esos jugadores no se puntúan.
- **Criterios que quedan más débiles en Wyscout por las columnas que faltan** (a revisar con usted):
  - *Equilibrio defensa-ataque* `DM_002` ({{peso:DM_002}}) queda solo con **interceptaciones**: pierde recuperaciones y duelos tras pérdida, que son lo que el criterio busca.
  - *Defensa de área* `CB_001`, *Duelo en la posición* `CB_004` ({{peso:CB_004}}) y la orientación del lateral `FB_001` y `FB_004` quedan **con los mismos cuatro indicadores** (duelos defensivos, su %, entradas e interceptaciones). En el central, defensa de área y duelo en la posición dan el mismo número.
  - Los seis criterios de **continuidad** pierden los **balones perdidos**, que eran su contrapeso: premian solo el volumen de pases.
- **Seis criterios de "continuidad en el juego"** traen en el mapeo los pases *logrados* pero no los *totales*. Sin el total no se puede calcular el % de acierto, así que va el volumen de pases logrados. Se puede corregir añadiendo `Pases` al mapeo (§6).
- **Wyscout no mide** tiro exterior, remate dentro del área, remate de cabeza ni balón parado: su export no separa los tiros por zona, ni por parte del cuerpo, ni el balón parado del juego abierto. En esos criterios solo hay lectura de SICS.

---

## 6. Decisiones que necesitamos que revise

Están ordenadas por importancia. Cada una se resuelve **editando la configuración**, sin tocar el programa.

### 6.1 Umbrales de las métricas nuevas (SICS)

| Parámetro | Valor actual | Afecta a | Pregunta |
|---|---|---|---|
| Zona "entre líneas" | campo rival, por delante del área, dentro de su ancho | `SH_004` ({{peso:SH_004}}), `TH_001` ({{peso:TH_001}}) | ¿Restringimos a los 15-20 m antes del área? Hoy da 219 recepciones por partido |
| "Fuera de la posición" del central | por delante de {{central_fuera_x}} m o fuera del ancho del área | `CB_005` ({{peso:CB_005}}) | ¿{{central_fuera_x}} m es la línea correcta para un central que sale a cortar? |
| Pase progresivo | avanza ≥ {{progresivo_m}} m | `DM_008` ({{peso:DM_008}}), `SH_010` ({{peso:SH_010}}) | ¿{{progresivo_m}} m, o una distancia relativa a dónde empieza? |
| Ventana tras centro rival | {{tras_centro_s}} s | `FB_001` ({{peso:FB_001}}) | ¿Razonable? |
| Ventana tras pérdida (contrapresión) | {{tras_perdida_s}} s | `DM_002` ({{peso:DM_002}}) | ¿{{tras_perdida_s}} s, o menos? |
| Ventana tras duelo aéreo (segunda jugada) | {{tras_aereo_s}} s | `DM_002` ({{peso:DM_002}}) | Sale escasa: ¿ampliamos? |
| Margen de "lado contrario" | {{lado_margen_m}} m pasado el centro | `WG_007` ({{peso:WG_007}}) | ¿Razonable? |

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
| **Goles provocados** (SICS) | Viene vacío en 17 de las 27 ligas (entre ellas la Serie A, Argentina, Colombia y Perú) y relleno en otras (Serie B, Uruguay Apertura, Brasil C) | `ST_008` *Generar peligro de forma individual* ({{peso:ST_008}}): en esas ligas se mide sin él. ¿Se pide a SICS o sale del criterio? |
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
