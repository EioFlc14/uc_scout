# UC Scout — Sistema de scouting y evaluación por datos

Documento de seguimiento del proyecto. Es la fuente de verdad del alcance, de las
fuentes de datos y de las decisiones tomadas. Actualizarlo cuando cambie algo, no
al final.

**Cliente:** CD Universidad Católica (Quito, Ecuador). Club profesional de Serie A
ecuatoriana, 3.º–4.º presupuesto del país.
**Estado:** auditoría de datos hecha sobre las muestras de `data/` · catálogo de
criterios **cerrado y ponderado** (`criterios_finales.xlsx`, 91 criterios) ·
definición propia criterio → métricas adoptada, ahora **por proveedor** y
revisable · cobertura de proveedores confirmada por el club · **`config/` en YAML
generado y verificado** · repositorio bajo git · sin código de pipeline todavía
**Última actualización:** 2026-08-30

---

## 1. Qué se está construyendo

Un sistema que evalúa jugadores —los propios y los de otras ligas— contra el
**perfil de criterios que el club define para cada puesto específico**.

1. **Evaluar el plantel actual** de la Cato contra el perfil de cada puesto.
2. **Buscar jugadores en otras ligas** con el mismo criterio, ajustando por nivel
   de liga y de equipo de origen.
3. **Enriquecer los candidatos** con datos de mercado (Transfermarkt): edad, club,
   valor, agente, contrato.

El sistema ordena y prioriza; la decisión final es del cuerpo técnico.

**Ligas en alcance:** Ecuador Serie A y B, Uruguay 1.ª, Colombia 1.ª, Panamá LPF,
Venezuela 1.ª.

---

## 2. Insumos actuales (`data/`)

| Archivo | Qué es |
|---|---|
| `260825_TFM_UC_Criterios&Metricas.xlsx` | **El catálogo definitivo y sus pesos**, con el nombre original del club. 5 hojas. Manda sobre el PDF y sobre el Excel de mapeo (§3.2). |
| `criterios_finales.xlsx` | **Es el mismo archivo, idéntico byte a byte** (mismo MD5, verificado el 2026-09-06). Se conserva porque los generadores lo referencian; no es una versión distinta. |
| `INDICADORES POR PUESTO ESPECÍFICO UC.pdf` | Los criterios de scouting del club, por puesto. 10 diapositivas, autor Yerai Canales Mena, 2026-08-10. **Superado por `criterios_finales.xlsx`.** |
| `Datos_Scouting_Wyscout-SICS.xlsx` | Mapeo criterio → métricas de cada fuente + KPIs + cobertura. 9 hojas. |
| `Player stats A. Londoño - Wyscout.xlsx` | Muestra de export Wyscout: 1 jugador, 188 partidos, 72 columnas. |
| `SICS.tv-players J24.csv` | Muestra de export SICS por partido: 12 jugadores, 142 columnas. |
| `LIBERTAD FC - UNIVERSIDAD CATOLICA.json` | Muestra de eventing SICS: 1 partido, 3.081 eventos, ambos equipos. |

Las tres muestras de datos (Wyscout, CSV de SICS y JSON de eventing)
corresponden al **mismo partido**: LigaPro Serie A,
fecha 24, Libertad FC – Universidad Católica 2:1, 2026-08-10. Eso permitió
cruzarlas y verificar consistencia (§4).

---

## 3. Marco de evaluación del club

### 3.1 Puestos

El club trabaja con **ocho puestos específicos** sobre un 4-3-3:

`ARQUERO · LATERAL · CENTRAL · MEDIOCENTRO · 2 ALTURA · 3 ALTURA · EXTREMO · DELANTERO`

- **2 ALTURA** = interior, por delante del mediocentro.
- **3 ALTURA** = jugador entre líneas, más cerca del área.
- El PDF no distingue lateral derecho/izquierdo ni extremo derecho/izquierdo:
  un solo perfil por par.

### 3.2 Criterios

Cada puesto tiene entre 7 y 16 criterios. En total, **91 criterios**.

> **La escala 1-2-3 que aparece junto a cada criterio no es parte de este
> sistema.** Es la hoja de valoración del ojeador que ve el partido en persona.
> Nuestro trabajo es el dato duro sobre ese mismo criterio; el ojeador hace lo
> propio desde su perspectiva con su escala. Son dos lecturas paralelas del
> mismo catálogo, no una sola nota.
>
> Consecuencias: el sistema **no emite valoraciones 1-2-3** ni intenta predecir
> la del ojeador, y las columnas `1`, `2`, `3` del Excel y del PDF se descartan
> al parsear. Lo que sí importa es que **el `criterio_id` sea la llave común**
> entre ambas lecturas, para poder ponerlas lado a lado en el informe.

### Catálogo y pesos: manda `criterios_finales.xlsx`

> **Decisión del club (2026-08-30): el catálogo definitivo, con sus nombres y sus
> pesos, es el de `criterios_finales.xlsx`.** Donde ese archivo se aparta del PDF
> —en el nombre de un criterio o en su existencia— manda el archivo. Esto sustituye
> a la decisión del 2026-08-15 ("manda el PDF"), que sigue siendo la que fijó los
> ids y las correcciones sobre el Excel de mapeo.

El archivo tiene 5 hojas: `Instrucciones`, `1.Criterios` (los ocho puestos con su
peso) y tres hojas `2.Metricas_*` (Central, Mediocentro, Delantero) con la lista
de métricas propuesta por criterio.

**El club respondió la parte 1 —los pesos— para los ocho puestos**, no solo para
los tres priorizados que pedía la instrucción. La parte 2 (marcar en la columna
`SUPER DESTACADAS` las métricas que de verdad les importan) **quedó en blanco en
las tres hojas**: sigue pendiente.

| Puesto | Criterios | Cambio |
|---|---|---|
| Arquero | 7 | 2 renombrados |
| Central | 12 | — |
| Lateral | 16 | 3 renombrados (solo acentos) |
| Mediocentro | 9 | 1 renombrado (erratas) |
| 2 altura | 10 | 2 renombrados |
| 3 altura | 13 | — |
| Extremo | **12** | **1 eliminado**, 1 renombrado |
| Delantero | 12 | — |
| **Total** | **91** | |

#### Lo único que cambia de fondo: el Extremo pierde un criterio

| Acción | ID | Criterio | Consecuencia |
|---|---|---|---|
| **Eliminado** | `WG_004` | Extremo · Juego al espacio, verticalidad | No aparece en `criterios_finales.xlsx`. El id queda **quemado**. |

Es el único criterio que desaparece, y **empeora la cobertura del Extremo**: era
uno de los que sí tenían dato (`mide` en Wyscout, `aproxima` en SICS), así que al
quitarlo el puesto pasa de 8 criterios medibles sobre 13 a **7 sobre 12** (§4.10).

#### Renombres, criterio por criterio

Los ids **no cambian**: el `criterio_id` sigue siendo la llave, y lo que se
actualiza es el nombre para mostrar. Dos de estos renombres no son cosméticos.

| ID | Nombre anterior (PDF) | Nombre final |
|---|---|---|
| `GK_006` | Dominio del espacio (ubicación) | Dominio del espacio, **relación con la línea** (ubicación) |
| `GK_007` | Comunicación, relación con la línea | **Comunicación** |
| `DM_002` | Equilibrio **defens** ataque (…) | Equilibrio **defensa** ataque (…) |
| `SH_002` | Continuidad, está conectado | **Continuidad en el juego** |
| `SH_004` | Ubicación sin balón, saber jugar entre líneas | Ubicación sin balón, saber jugar entre líneas **(perfilarse para jugar hacia delante)** |
| `WG_002` | Jugar en el sitio, repetir acciones | **Jugar en el sitio** |
| `FB_002` · `FB_004` · `FB_006` | (acentos) | Orientacion… · orientacion… · Juego aereo |

Dos observaciones que importan al mapeo:

- **`GK_006` / `GK_007` se repartieron distinto.** "Relación con la línea" pasa de
  ser parte del criterio de comunicación a ser parte del de dominio del espacio.
  `GK_007` queda como "Comunicación" a secas — sigue sin ser medible con datos,
  pero ahora `GK_006` carga con una idea (relación con la línea defensiva) que
  tampoco lo es del todo. Revisar su definición al construir los modelos.
- **`SH_002` recupera el nombre "Continuidad en el juego"**, que es exactamente el
  del retirado `SH_011`. **No se reabre `SH_011`**: el id quemado sigue quemado y
  el criterio vivo es `SH_002`.

Se mantienen íntegras las correcciones del 2026-08-15 sobre el Excel de mapeo, con
sus ids quemados: añadidos `FB_016`, `WG_013`, `WG_014`; retirados `WG_005`,
`SH_011`; `ST_010` consolidado en `ST_009`. Los tres criterios añadidos siguen sin
mapeo del club: su traducción a métricas es propuesta nuestra y sigue pendiente de
validación.

### Pesos por criterio (`1.Criterios`)

**Los ocho puestos están ponderados y cada uno suma exactamente 100 %** —
verificado. Sustituyen a la nota anterior de que no había pesos en el material
entregado. Siguen siendo configuración editable (§5.7): el club puede cambiarlos
sin tocar el pipeline.

Lo que el club priorizó, en una lectura rápida:

| Puesto | Los tres criterios de mayor peso |
|---|---|
| Arquero | Blocaje/desvío/despeje 25 % · Juego aéreo 20 % · Dominio del espacio 15 % |
| Central | Duelo fuera de la posición **27 %** · Duelo en la posición 17 % · Juego aéreo 12 % |
| Lateral | Orientación como próximo 12 % · 1x1 defensivo 12 % · (empate a 10 %) |
| Mediocentro | Dar continuidad jugando hacia delante **25 %** · Equilibrio defensa-ataque 15 % · Salida en corto 15 % |
| 2 altura | Ubicación sin balón entre líneas **20 %** · Juego al espacio 15 % · Calidad técnica 12 % |
| 3 altura | Ubicación sin balón en MCB 15 % · Tiro exterior 12 % · Jugar en el sitio 10 % |
| Extremo | Juego interior 15 % · **Desequilibrio por velocidad 15 %** · Desequilibrio en estático 12 % |
| Delantero | Calidad en la finalización **25 %** · (cuatro empatados a 10 %) |

El perfil de central que describen es marcadamente defensivo: **44 % del peso en
los dos criterios de duelo**, y solo 4 % entre salida larga y ABP ofensivo. El
mediocentro es de circulación hacia delante (25 %) y el delantero, de definición
(25 %).

### 3.3 El mapeo ya existente (`Datos_Scouting_Wyscout-SICS.xlsx`)

> Esta sección describe el Excel de mapeo **tal como lo entregó el club**, sobre
> el catálogo de 92 criterios y con los nombres del PDF. Se conserva porque es la
> referencia de origen, pero **el catálogo vigente es el de §3.2** y el mapeo que
> se adopta es el propio (§4.8), ahora partido por proveedor (§5.1).

Es el activo más valioso de los insumos: **la traducción criterio → dato ya está
hecha**, criterio por criterio. Estructura de las 8 hojas de puesto:

`ID · Tipo de comportamiento · Criterio scouting · 1 · 2 · 3 · Objetivo · Wyscout · SICS · JSON Eventing · KPIs recomendados · Cobertura · Fuente principal · Observaciones`

Los IDs siguen el patrón `GK_/CB_/FB_/DM_/SH_/TH_/WG_/ST_` + número.
La 9.ª hoja, **`Correspondencias DB`**, es el mismo mapeo en formato largo y
listo para cargar: `criterio_id · posicion · fuente · metrica_evento · orden`,
868 filas, 296 referencias Wyscout, 305 SICS y 267 JSON. Cubre 91 de sus 92
criterios (`GK_007` es cualitativo puro) y **no cubre los tres añadidos desde el
PDF** (`FB_016`, `WG_013`, `WG_014`).

**Cobertura declarada, ya sobre el catálogo del PDF (92 criterios):**

| Cobertura | Criterios | Lectura |
|---|---|---|
| Excelente | 33 | medible con datos, sin reservas |
| Buena | 37 | medible, con contexto |
| Parcial | 20 | los datos aproximan, no miden |
| Cualitativa | 1 | `GK_007` comunicación/liderazgo: solo vídeo |

**16 criterios tienen "Video" como fuente principal**, no datos. Son en su
mayoría de posicionamiento sin balón —coordinación de línea, vigilancias
ofensivas, retorno, jugar en el sitio, conexión en fase defensiva— más los dos
de desequilibrio por velocidad, que necesitan tracking o GPS.

> Consecuencia directa: **un score de datos nunca cubre el 100 % del perfil de un
> puesto**, y no debe pretenderlo. Esos 16 criterios más `GK_007` son
> exactamente el territorio del ojeador. El informe los muestra como criterios
> sin dato —no como huecos— y el % de cobertura por puesto es un dato de salida
> más. El Extremo será el puesto con menor cobertura por datos.

---

## 4. Auditoría de las fuentes (verificada sobre las muestras)

### 4.1 JSON de eventing SICS — la fuente base

Estructura real del archivo:

```
matchId, type ("x17"), description ("PostMatchData"), timestamp
matchData: id · date · matchday · season · competition · group
           homeTeam/awayTeam: {id, name, player[]}   ← alineaciones con id, dorsal,
                                                       posición, status start/sub,
                                                       module_position
           homeModule ("5-4-1") · awayModule ("4-2-3-1") · attackingDirection
event[]:  team · playerFrom[] · playerTo · event{id,description} · tag[]
          period · startMinute/Second · endMinute/Second
          startPoint/endPoint · startPointNorm/endPointNorm · idEvent · idGroup
```

Hechos verificados en la muestra:

- **46 tipos de evento y 85 tags distintos** (que aparecen en 171 combinaciones
  evento-tag distintas; una versión anterior de este documento llamaba "171 tags"
  a ese número de combinaciones). Volumen: Pass 942, Offensive Action 401,
  Possession Phase 180, Defensive Action 172, Ball Recovery 135, Duel Won/Lost
  106 cada uno, Shot 34, Pressure 31, Ball Carry 22.
- **Cancha 105 × 68**, coordenadas `"x;y"` como string. `*PointNorm` es la
  posición **normalizada a dirección de ataque** (espejo `105-x, 68-y` cuando el
  equipo ataca de derecha a izquierda): 1.520 eventos con norm = raw y 1.351 con
  norm = espejo. **Usar siempre las Norm** para cualquier métrica espacial.
- **Todo evento está espejado**: cada acción genera su gemela contraria
  (`Shot`/`Shot Against`, `Killer Pass`/`Killer Pass Against`, `Duel Won`/
  `Duel Lost`, `Set Pieces`/`Set Pieces Against`). **Riesgo de doble conteo**:
  filtrar siempre por equipo + tipo de evento propio.
- **`idGroup` enlaza los eventos de una misma jugada** (la acción, su espejo y
  los eventos de contexto). Es la llave para reconstruir secuencias: pase →
  remate, pérdida → presión, conducción → centro.
- **567 eventos (18 %) no tienen `playerFrom`.** Desglosado, casi todo tiene
  explicación y solo una parte es pérdida real:

  | Clase | Eventos | ¿Se pierde información? |
  |---|---|---|
  | Espejos "Against" (`Killer Pass Against`, `Set Pieces Against`, `Side Balls Against`, `Assist Against`, `One-Two Against`) | 185 | **No.** El autor está en el evento gemelo del mismo `idGroup`. |
  | Fases de equipo (`Possession Phase`, `Build up`, `Attacking/Defending Box`, `Transition`, `Game Interruption`, `Offside Provoked`) | 299 | **No.** Son de equipo por naturaleza. |
  | `Ball Recovery` marcadas `asSOLO` | 47 de 135 | **Sí, parcial.** 35 % de las recuperaciones quedan a nivel equipo. |
  | `Defensive Action` | 5 de 172 | Marginal (3 %). |
  | **`Pressure`** | **31 de 31** | **Sí, total.** Ninguna presión es atribuible a un jugador. |

  Las recuperaciones `asSOLO` **no son un fallo de parseo ni un dato faltante**:
  el propio CSV de SICS tampoco las reparte. Verificado sumando las
  recuperaciones atribuidas del JSON contra la columna `Ball Recoveries` del CSV
  para los 12 jugadores — coinciden exactamente, las 12 filas.
  `Pressure` sí es un hueco de verdad, y encima 31 presiones en un partido
  entero es un volumen sospechosamente bajo. Todo criterio cuyo KPI sea
  "presiones/90" hay que reformularlo sobre recuperaciones y duelos, o mandarlo
  a vídeo.
- Los nombres de evento **traen saltos de línea internos** (`"Duel \nLost"`,
  `"Offensive \nAction"`). Normalizar espacios al parsear.
- El minuto **reinicia por período** (1t: 0-50, 2t: 0-55). No es minuto absoluto.
- **31 jugadores con eventos** (ambos equipos, titulares y suplentes).
- No trae métricas de modelo: **no hay xG, xT ni xA en el JSON**.

### 4.2 Hallazgo principal: el JSON reproduce exactamente el CSV de SICS

Se recalcularon desde el JSON las estadísticas de los 12 jugadores del CSV.
**Coincidencia perfecta en las cinco métricas probadas** (pases, pases precisos,
tiros, dribles, killer passes) para los 12 jugadores, sin una sola diferencia.

Consecuencias operativas:

- La descarga del **CSV por partido es redundante** para todo lo que sea conteo
  de eventos. El JSON entrega lo mismo, para **los dos equipos**, en el mismo
  minuto de descarga.
- El CSV **solo aporta las métricas de modelo** que el JSON no trae: `xG`,
  `xGOT`, `xA`, `xAs`, `xOvA`, `Shot Quality`, `no-penalty xG`, `open-play xG`,
  `xT`, `xT from passes`, `xT from carries`, `Aggression Index`,
  `GK Goals Prevented`, `Faced Expected Goals on Target`.
- **Además el CSV viene incompleto:** trae 12 jugadores de los 16 del acta.
  Falta `MARTINEZ FACUNDO`, que fue **titular**, y tres suplentes. El JSON sí los
  tiene. Confirmar con SICS si el export filtra por minutos o si truncó.

> **Decisión derivada:** el JSON es la fuente primaria de eventing y el CSV se
> descarga solo si se necesitan las métricas de modelo. Esto cambia el reparto
> del cuello de botella: el límite real del proveedor son los **~45 JSON por
> semana**, no el tiempo de descarga.

### 4.3 Wyscout vs SICS: definiciones incompatibles

Mismo jugador, mismo partido (Londoño, Libertad-UC, 55 minutos):

| Métrica | Wyscout | SICS | Comentario |
|---|---|---|---|
| Minutos | 55 | 55 | coinciden |
| Tiros | 2 (1 a puerta) | 2 (2 a puerta) | difiere "a puerta" |
| Pases / precisos | 20 / 18 | 19 / 16 | ~5-10 % de diferencia |
| Pases recibidos | 15 | 20 | **33 % de diferencia** |
| Regates / logrados | 4 / 3 | 0 | **incompatible** |
| Duelos / ganados | 11 / 5 | 4 (2 of. + 2 def.) | **incompatible** |
| Centros / precisos | 2 / 2 | 2 / 1 | difiere precisión |
| xG | 0.10 | 0.12 | modelos distintos |
| xA | 0.12 | 0.11 | modelos distintos |
| Toques en área rival | 2 | 1 | difiere el criterio de zona |

> **Regla de diseño, no negociable:** una métrica se calcula con **una sola
> fuente**. Nada de promediar Wyscout con SICS ni de rellenar huecos de una con
> la otra. Cada score debe declarar de qué fuente salió, y los z-scores se
> calculan dentro de la misma fuente y la misma liga.

### 4.4 Wyscout — export por jugador

- 188 filas = **carrera completa** del jugador (2020-11 → 2026-08), no solo la
  temporada en curso. 13 competiciones distintas (Guatemala, Ecuador, Panamá,
  Portugal, Sudamericana, selecciones).
- 72 columnas, con **encabezados combinados de dos celdas** (`Tiros / logrados`
  ocupa dos columnas; la segunda tiene el encabezado vacío). Ojo: no todos los
  pares son "total / exitoso" — `Balones perdidos / propia mitad` y
  `Balones recuperados / mitad adv.` son total y **subconjunto por zona**.
- Sin celdas vacías. 4 filas con `Posición específica = 0` (apariciones de pocos
  minutos).
- **El archivo no contiene el nombre ni el id del jugador**: la identidad está
  solo en el nombre del archivo. El parser debe extraerla de ahí.

### 4.5 SICS — CSV por partido

- 142 columnas, en **inglés** (el mapeo del Excel las nombra en español: hace
  falta una capa de traducción de nombres).
- **Las columnas 1-3 están desalineadas respecto al encabezado**: `Team`
  contiene la posición macro, `Position` contiene la posición detallada y
  `Detailed position` viene vacía. **El archivo no dice de qué equipo es.**
- Tampoco trae fecha ni identificador de partido: solo el nombre del archivo
  (`J24`) indica la jornada.
- `Citizenship` incluye año de nacimiento (`Panama ('01)`) — sirve para
  desambiguar identidades.
- `Play Time` cuenta el añadido (106 minutos = partido completo).

### 4.6 Identidad de jugadores

- **Dentro del ecosistema SICS está resuelto**: los nombres del CSV coinciden
  literalmente con `lastName + firstName` del JSON en los 12 casos, y el JSON
  además trae `id` numérico estable de jugador y de equipo.
- **Wyscout es el problema**: sin nombre dentro del archivo, sin id, y con
  grafías distintas (`LONDONO` en SICS vs `A. Londoño` en el nombre de archivo
  de Wyscout). Hace falta una **tabla maestra de jugadores** con equivalencias
  entre SICS id, nombre Wyscout y Transfermarkt id, resuelta por
  nombre + fecha/año de nacimiento + club.

### 4.7 Qué cubre cada proveedor por separado

→ **`analysis/Cobertura_Wyscout_vs_SICS.xlsx`**, generado por
`analysis/gen_cobertura.py` (volver a correrlo cuando cambie el catálogo o los
diccionarios). Mismo formato que el Excel del club: una hoja por puesto en el
orden del PDF, criterio por criterio, más `Resumen`, `Cambios de catálogo`, los
dos diccionarios de traducción nombre-citado → columna real y el vocabulario del
JSON. Ese vocabulario son **46 tipos de evento y 85 tags distintos**, que
aparecen en 171 combinaciones evento-tag distintas.

Método: cada métrica que el mapeo cita se verificó **contra las columnas reales
de los exports**, no contra el menú de la plataforma. `Completa` = todas las
métricas citadas existen; `Parcial` = algunas; `Nula` = ninguna. Los 91
criterios son los de `criterios_finales.xlsx`.

| Fuente | Completa | Parcial | Nula |
|---|---|---|---|
| Wyscout | 83 | 6 | 2 |
| SICS (CSV + JSON) | 78 | 12 | 1 |

Ventaja por criterio: **Wyscout 12 · SICS 7 · empate 71 · ninguna 1**.

### Qué se resuelve SOLO con datos (hoja `Solo datos`)

Sin vídeo y sin ojeador. Los 91 criterios están todos, ordenados por bloque:
`A` = medible sin reservas y con todas sus métricas disponibles en ese
proveedor · `B` = medible pero el mapeo pide contexto, o al proveedor le falta
alguna métrica · `C` = el mapeo lo manda a vídeo, el dato solo aproxima, o no
hay métricas.

| Bloque | Criterios |
|---|---|
| 1 · Completo con datos en **ambas** fuentes | **21** |
| 2 · Completo con datos **solo con Wyscout** | 2 |
| 3 · Completo con datos **solo con SICS** | 8 |
| 4 · Con datos, con reservas | **39** |
| 5 · No lo resuelve ninguna fuente | 21 |

> **Corrección de método (2026-08-18).** La primera versión de este análisis
> verificaba si las métricas citadas **existen** en el export, no si **miden el
> criterio**. Eso producía falsos "completo": "Tiro exterior" cita `Tiros` de
> Wyscout, esa columna existe, pero es el total de tiros y no permite aislar los
> de fuera del área. Ahora cada criterio declara además **qué distinción exige**
> (zona, parte del cuerpo, origen, secuencia) y se comprueba si la fuente puede
> darla. Los números de arriba son los corregidos; los de la versión anterior
> eran 29 / 4 / 0 / 38 / 21.

Lecturas que salen de ahí:

- **21 criterios se resuelven hoy, completos, con cualquiera de las dos.** Es el
  terreno firme para la primera versión: finalización, llegada al área, salida de
  balón, desplazamiento largo, duelo aéreo, 1x1, desborde y último pase.
- Los 2 del bloque 2 caen **por despejes**, la única laguna de SICS.
- **El bloque 3 ya no está vacío: son 8, y seis son por zona de remate.** El
  export de Wyscout no separa los tiros dentro/fuera del área ni identifica los
  remates de cabeza; el CSV de SICS sí. Afecta a los tres "Tiro exterior"
  (`DM_006`, `SH_007`, `TH_005`), los dos "Capacidad de remate dentro de área"
  (`SH_008`, `TH_006`) y `ST_007` remate de cabeza.
- El bloque 5 concentra lo esperable —coordinación de línea, retornos, jugar en
  el sitio, vigilancias, ambos perfiles— más los dos de velocidad. Es la agenda
  del ojeador, y es sana: son 21 de 91, no la mitad.

### Qué exige coordenadas (hoja `Necesitan coordenadas`)

Las coordenadas XY existen **solo en el JSON de eventing de SICS**. Ni el export
de Wyscout ni el CSV de SICS las traen: los dos entregan totales por partido.

Pero "el mapeo menciona coordenadas" no es lo mismo que "hacen falta
coordenadas": la mayoría de los criterios menciona algo espacial, y en casi todos
el proveedor ya hizo el filtro de zona y entrega la columna agregada
(`Toques en el área de penalti` de Wyscout **ya es** un filtro espacial). Lo que
queda cuando se descuenta eso:

| | Criterios |
|---|---|
| Lo resuelve un agregado de SICS — **no** hacen falta coordenadas | 11 |
| **Solo** lo resuelve el eventing (JSON): coordenadas o secuencias | **22** |
| No lo resuelve ninguna fuente: haría falta tracking o GPS | 18 |

Los 22 que sí dependen del eventing son de cuatro tipos: **zona defensiva propia**
(`CB_001`, `FB_004`, `CB_005`), **coordenada de recepción** (`SH_004`, `TH_001`,
`WG_003`, `WG_007`, `SH_006`), **secuencias** (`FB_007`, `SH_002`, `FB_009`,
`ST_001`, `ST_005`, `DM_002`, `FB_001`) y **ventanas de tiempo** — presión tras
pérdida y tempo (`SH_001`, `TH_011`, `WG_009`, `FB_014`, `DM_008`, `SH_010`,
`TH_010`).

### Escenario mixto (hoja `Escenario mixto`)

**No es recomendable, y se documenta solo para poder informarlo.** Cuántos
criterios se cubrirían en cada escenario:

| Escenario | Completo (A) | Con reservas (B) | Sin datos (C) |
|---|---|---|---|
| Solo Wyscout | 23 | 40 | 29 |
| Solo SICS (CSV + JSON) | 29 | 40 | 23 |
| **Mixto: la mejor de las dos por criterio** | **31** | 40 | 21 |

> El dato que decide: **mezclar las dos fuentes suma 2 criterios sobre usar solo
> SICS** (31 contra 29). Ese es todo el beneficio. A cambio se pierde la
> comparabilidad de los scores —el mismo jugador tiene 4 regates en Wyscout y 0
> en SICS, 11 duelos contra 4—, se mantienen dos pipelines completos y, sobre
> todo, **el problema no se arregla fuera de Ecuador**: SICS solo está confirmada
> en LigaPro, así que los criterios que ella cubría quedarían vacíos justo en los
> jugadores de mercado, que son los que hay que comparar.
>
> Si aun así se decidiera mezclar, el mínimo exigible sería: cada criterio
> declara su fuente en el informe, el z-score se calcula dentro de la misma
> fuente y liga, y **nunca** se comparan dos jugadores medidos con proveedores
> distintos en un mismo ranking.

### Detalle criterio por criterio

#### Bloque 1 · Completo con datos en las dos fuentes (21)

- `GK_005` · Arquero · Juego de pies (golpeos, toma de decisión)
- `CB_004` · Central · Duelo Defensa en la posición, marcaje y anticipación
- `CB_008` · Central · Salida de balón (juego en corto)
- `CB_009` · Central · Capacidad de desplazamiento de balón, jugar lejos (Precisión, calidad media y larga dist)
- `FB_005` · Lateral · 1x1 defensivo
- `FB_006` · Lateral · Juego aéreo
- `FB_012` · Lateral · Calidad en los golpeos (Despl y centros)
- `FB_013` · Lateral · Desequilibrio en estático
- `DM_003` · Mediocentro · Dar continuidad al juego jugando hacia delante
- `DM_004` · Mediocentro · Salida de balón en corto
- `DM_005` · Mediocentro · Desplazamiento de balón (media larga distancia)
- `DM_007` · Mediocentro · Llegada a área
- `TH_004` · 3 altura · Llegada a área
- `TH_007` · 3 altura · Desborde
- `TH_008` · 3 altura · Último pase, asistente
- `WG_013` · Extremo · Desequilibrio en estático
- `WG_006` · Extremo · Calidad técnica, centro y tiro
- `WG_011` · Extremo · Duelo defensivo, difícil de superar
- `ST_002` · Delantero · Juego aéreo
- `ST_006` · Delantero · Calidad en la finalización
- `ST_008` · Delantero · Generar peligro de forma individual

#### Bloque 2 · Completo con datos solo con Wyscout (2)

Los dos caen por lo mismo: SICS no tiene despejes.

- `GK_001` · Arquero · Blocaje, desvío, despeje (calidad técnica) — WY A / SICS B
- `CB_002` · Central · Juego aéreo — WY A / SICS B

#### Bloque 3 · Completo con datos solo con SICS (8)

Seis de los ocho son por **zona o tipo de remate**: el export de Wyscout entrega
`Tiros / logrados` como total y no identifica los remates de cabeza.

- `DM_006` · Mediocentro · Tiro exterior — WY C / SICS A: exige tiros separados por zona (fuera del área)
- `SH_006` · 2 altura · Llegada a área (Entrada 2ª línea) — WY B / SICS A: exige origen de la llegada (entrada desde 2ª línea)
- `SH_007` · 2 altura · Tiro exterior — WY C / SICS A: exige tiros separados por zona (fuera del área)
- `SH_008` · 2 altura · Capacidad de remate (dentro de área) — WY C / SICS A: exige tiros separados por zona (dentro del área)
- `TH_005` · 3 altura · Tiro exterior — WY C / SICS A: exige tiros separados por zona (fuera del área)
- `TH_006` · 3 altura · Capacidad de remate (dentro de área) — WY C / SICS A: exige tiros separados por zona (dentro del área)
- `ST_003` · Delantero · Juego asociativo — WY B / SICS A: exige paredes y red de pases
- `ST_007` · Delantero · Remate de cabeza — WY C / SICS A: exige remates de cabeza identificados

#### Bloque 4 · Con datos, pero con reservas (39)

El dato existe y se puede calcular; lo que se advierte es que el número solo no
alcanza para juzgar el comportamiento, o que es un proxy. Se calculan y se
entregan, marcados.

- `GK_004` · Arquero · Juego de manos (saque, toma de decisión)
- `GK_006` · Arquero · Dominio del espacio (ubicación)
- `CB_001` · Central · Defensa de área — WY C / SICS B: exige acciones defensivas dentro del área PROPIA
- `CB_005` · Central · Duelo Defensa fuera de la posición, contundente y expeditivo en el corte
- `CB_006` · Central · Despejes orientados (laterales y dentro del campo) — WY B / SICS C: exige despejes, y su punto final
- `CB_010` · Central · ABP ofensivo
- `CB_011` · Central · ABP defensivo
- `CB_012` · Central · Continuidad en el juego
- `FB_001` · Lateral · Orientación en balones laterales como próximo
- `FB_004` · Lateral · Defensa de área, orientación y marcaje — WY C / SICS B: exige acciones defensivas dentro del área PROPIA
- `FB_007` · Lateral · Relación con su extremo e interior
- `FB_008` · Lateral · Despejes orientados (laterales y dentro del campo) — WY B / SICS C: exige despejes, y su punto final
- `FB_010` · Lateral · ABP Defensivo
- `FB_011` · Lateral · Con recorrido (Jugar desde el sitio)
- `FB_014` · Lateral · Pase bajo presión
- `FB_015` · Lateral · Continuidad en el juego
- `DM_002` · Mediocentro · Equilibrio defens ataque (ajustes para equilibrar equipo ante posibles descompensaciones, 2ªs jugadas)
- `DM_009` · Mediocentro · Continuidad en el juego
- `SH_001` · 2 altura · Presión tras pérdida, evitar progresión
- `SH_002` · 2 altura · Continuidad, está conectado
- `SH_004` · 2 altura · Ubicación sin balón, saber jugar entre líneas
- `SH_005` · 2 altura · Juego al espacio (no solo al pie), verticalidad
- `SH_009` · 2 altura · Calidad técnica; controles, pases, golpeos, tiros
- `TH_001` · 3 altura · Ubicación sin balón en MCB, saber jugar entre líneas (perfilarse para jugar hacia delante)
- `TH_002` · 3 altura · Juego al espacio (no solo al pie), verticalidad
- `TH_009` · 3 altura · Calidad técnica; controles, pases, golpeos, tiros
- `TH_010` · 3 altura · Control del ritmo de juego, acelerar en metros finales
- `TH_011` · 3 altura · Presión tras pérdida, evitar progresión
- `TH_013` · 3 altura · Continuidad en el juego
- `WG_003` · Extremo · Juego interior (capacidad de asociarse por dentro)
- `WG_007` · Extremo · Llegada a área desde lado contrario (intención, ubicación y continuidad)
- `WG_009` · Extremo · Presión tras pérdida, evitar progresión
- `WG_012` · Extremo · Continuidad en el juego
- `ST_001` · Delantero · Dar salida, juego de espaldas
- `ST_004` · Delantero · Juego al espacio
- `ST_005` · Delantero · Toma de decisión en área
- `ST_009` · Delantero · Presencia defensiva
- `ST_012` · Delantero · Difícil de superar
- `ST_013` · Delantero · Continuidad en el juego

#### Bloque 5 · No lo resuelve ninguna fuente (21)

Es la agenda del ojeador.

- `GK_002` · Arquero · Juego aéreo
- `GK_003` · Arquero · 1X1
- `GK_007` · Arquero · Comunicación, relación con la línea
- `CB_003` · Central · Coordinación con su línea, altura y distancia con su línea
- `CB_007` · Central · Vigilancias ofensivas (Concentración de los alejados)
- `FB_002` · Lateral · Orientación en balones laterales como alejado
- `FB_003` · Lateral · Coordinación con su línea
- `FB_009` · Lateral · Defensa de pared
- `FB_016` · Lateral · Desequilibrio por velocidad
- `DM_001` · Mediocentro · Equilibrio ataque defensa, abarcar campo (defensa amplitud)
- `DM_008` · Mediocentro · Control del ritmo de juego
- `SH_003` · 2 altura · Retorno
- `SH_010` · 2 altura · Control del ritmo de juego
- `TH_003` · 3 altura · Jugar en el sitio
- `TH_012` · 3 altura · Retorno
- `WG_001` · Extremo · Saber jugar por ambos perfiles
- `WG_002` · Extremo · Jugar en el sitio, repetir acciones
- `WG_014` · Extremo · Desequilibrio por velocidad
- `WG_008` · Extremo · Conectado en fase defensiva siendo alejado
- `WG_010` · Extremo · Retornos
- `ST_011` · Delantero · Retorno

### 4.8 Definición propia criterio → métricas

→ **`analysis/Metricas_por_criterio.xlsx`**, generado por `analysis/gen_metricas.py`
desde las definiciones de `analysis/metricas_por_criterio.py`.

Es el mismo formato que el Excel del club —una hoja por puesto— pero la
definición **se construyó desde los datos**: partiendo del texto de cada criterio
y del inventario real de columnas de cada fuente, no traduciendo el mapeo
existente. Después se comparó contra el del club, y cada hoja lleva una columna
que dice si coincide o en qué se aparta.

**El generador valida y falla si algo no cuadra**: cada columna de Wyscout debe
existir en el export, cada columna de SICS en el CSV, cada `ev:` y `tag:` en el
vocabulario real del JSON. Hoy: 304 métricas de Wyscout, 369 del CSV de SICS y
304 referencias al eventing, todas verificadas.

Fidelidad por fuente, sobre los 91 criterios:

| | mide | aproxima | no mide |
|---|---|---|---|
| Wyscout | 25 | 30 | **36** |
| SICS | 34 | 39 | 18 |

Los 18 que SICS no mide son exactamente los que **ninguna fuente** resuelve
(§4.7, bloque 5). Los 36 de Wyscout son esos 18 más otros 18 que SICS sí puede.
Wyscout pierde un `mide` respecto de la versión de 92 criterios: era `WG_004`.

**Solo un criterio queda sin definición: `GK_007`** (ahora, tras el renombre del
club, "Comunicación" a secas — §3.2). Los otros 90 tienen entrada, incluidos los
18 que ninguna fuente mide: en esos,
la entrada es un `deriv:` que **nombra la causa** —`requiere tracking`,
`no genera evento`, `no está en el dato`— y el KPI dice explícitamente que no hay
métrica. Es un nulo documentado, no un hueco.

#### Dónde esta definición se aparta del mapeo del club

**Métricas que el mapeo cita y no existen:**

- Wyscout: `Toques en área` (la columna se llama `Toques en el área de penalti`),
  `Pérdidas`, `Recuperaciones`, `Fueras de juego` (nombres reales distintos) y
  `Duelos defensivos en campo propio` (no existe: no hay desglose por zona).
- SICS: `Despejes`. No está en el CSV ni en el eventing. Afecta a siete criterios.

**Métricas que existen pero no miden el criterio:**

- `Tiros` de Wyscout mapeado a "tiro exterior" y a "remate dentro del área": es
  el total y no separa por zona (`DM_006`, `SH_007`, `SH_008`, `TH_005`, `TH_006`).
- `Tiros`/`Goles` de Wyscout mapeados a "remate de cabeza" (`ST_007`).
- Duelos aéreos de Wyscout mapeados a ABP ofensivo y defensivo: no permiten
  aislar el balón parado del juego abierto (`CB_010`, `CB_011`, `FB_010`).

**Columnas reales que el mapeo no usaba y miden mejor el criterio:**

| Columna | Fuente | Criterio | Por qué importa |
|---|---|---|---|
| `Claims` | SICS | `GK_002` | El mapeo decía "no existen claims consistentes". Sí existen, con los tags `Held` / `Not held` que son el matiz del criterio. **Pero el volumen es mínimo:** 2 en todo el partido de muestra, 0 para el arquero de la Cato. Solo sirve como acumulado de temporada. |
| `Set Pieces: Corner / Free Kick` y sus concedidos | SICS | `CB_010`, `CB_011`, `FB_010` | Resuelven los tres criterios de ABP, que sin esto no son calculables. |
| `no-penalty xG`, `open-play xG` | SICS | `ST_006` | Sin aislar los penaltis, un penaltista parece mejor finalizador de lo que es. |
| `Killer Passes Received` | SICS | `SH_004`, `TH_001` | Mejor señal de recepción entre líneas que el total de pases recibidos. |
| `Suffered Dribbling` | SICS | `FB_005`, `WG_011` | Mide "ser superado", que es el núcleo del criterio. |
| `Second assists` | Wyscout | `TH_008` | El pase previo a la asistencia. |
| `Cut Back` | SICS | `FB_012`, `WG_006` | Tipología de centro. |

**Métrica que el mapeo recomienda y no se debe usar:** "presiones/90" en
`SH_001`, `TH_011`, `WG_009` y `ST_009`. El evento `Pressure` no tiene jugador
asignado en ninguno de sus 31 casos (§4.1), así que no es atribuible. Esos
criterios se construyen sobre recuperaciones altas y la ventana temporal tras la
pérdida.

### 4.9 Las dos opciones de mapeo, comparadas

→ **`analysis/Comparacion_mapeos.xlsx`**, generado por
`analysis/gen_comparacion.py`. Compara las dos alternativas que hay sobre la
mesa —el mapeo del club (§3.3) y la definición propia (§4.8)— **como opciones,
no como original y auditoría**.

Para compararlas hay que ponerlas en el mismo idioma: el club cita las métricas
con nombre libre y en español (también las de SICS, que en el CSV están en
inglés); la definición propia usa el nombre real de columna. La traducción usa
los diccionarios ya validados de `gen_cobertura.py`, que **cubren el 100 %** de
las citas del club: 64 nombres de Wyscout y 88 de SICS, ninguno sin resolver.

| | Club | Propia |
|---|---|---|
| Wyscout · referencias | 282 | 304 |
| Wyscout · columnas distintas | 53 | 63 |
| SICS · referencias | 303 | 369 |
| SICS · columnas distintas | 89 | 107 |

**El desacuerdo no es sobre qué columnas sirven, sino sobre a qué criterio
pertenece cada una.** De las 42 asignaciones de Wyscout que solo tiene el club,
**41 la opción propia también las usa, colgadas de otro criterio**; solo
`Tarjeta roja` desaparece. En SICS, 53 de 63 son reasignación y 10 quedan fuera.

**La diferencia sistemática está en los pares total/éxito.** De las 60 métricas
de Wyscout que solo tiene la propia, **39 son la mitad "lograda/ganada/precisa"
de un par que el club citaba solo como total**: cita `Entradas` pero no
`Entradas logradas`, `Duelos ofensivos` pero no `Duelos ofensivos ganados`.
Consecuencia práctica: varios KPI que el propio mapeo del club recomienda
("% de acierto", "% ganados") **no son calculables con las métricas que él mismo
lista**. Es el hallazgo más accionable del cruce.

**En SICS la propia se apoya en columnas que el club no usaba:** `Third Passes`
(6 criterios), `Killer Passes Received` (4), `no-penalty xG` (3),
`Shots Goal from Outside The Box`, y los `Set Pieces:` de los criterios de ABP.

**20 citas del club no tienen columna real.** 14 son `Despejes` de SICS —el
hueco conocido, que arrastra a arquero, central y lateral—. Las otras 6 son de
Wyscout (`Duelos defensivos en campo propio`, `Pases en profundidad recibidos
como contexto` y similares), que no existen porque el export no desglosa por
zona.

Grado de coincidencia sobre los 91 criterios: **9 idénticos · 56 alta (≥60 %) ·
19 media · 16 baja (<30 %)**. Por puesto, el solapamiento medio va del 71 % en
Mediocentro al **43 % en Extremo**, coherente con que es el puesto donde el
catálogo cambió de forma (§3.2) y el de menor cobertura por datos.

#### La única diferencia de fondo: los criterios que ninguna fuente mide

Los 16 criterios de coincidencia baja no son un desacuerdo técnico sino una
**decisión de diseño distinta**. Doce de ellos —`CB_003`, `CB_007`, `FB_002`,
`FB_003`, `SH_003`, `TH_003`, `TH_012`, `WG_001`, `WG_002`, `WG_008`, `WG_010`,
`ST_011`— son los de coordinación de línea, retorno y jugar en el sitio:

- **El club sí les asigna métricas**, pero los marca `Cobertura = Parcial` y
  `Fuente principal = Video`, y 11 de esas citas dicen literalmente
  *"como contexto"*. Es decir: números para mirar **junto al** vídeo.
- **La opción propia los deja sin métrica** y escribe la causa.

Los otros 4 son `GK_007` y los tres criterios añadidos desde el PDF (`FB_016`,
`WG_013`, `WG_014`), que el Excel del club no tenía.

### 4.10 Cobertura por puesto — ahora ponderada

La cobertura por datos **no se reparte pareja entre puestos**. Con los pesos del
club ya sobre la mesa (§3.2) esto deja de ser una advertencia y pasa a ser un
número: **cuánto del perfil que el club dice querer se queda sin medir**.

**Por número de criterios** (fidelidad SICS, catálogo de 91):

| Puesto | Criterios | Mide | Aproxima | No mide |
|---|---|---|---|---|
| Delantero | 12 | 6 | 5 | 1 (8 %) |
| 2 altura | 10 | 2 | 7 | 1 (10 %) |
| Mediocentro | 9 | 4 | 4 | 1 (11 %) |
| Arquero | 7 | 4 | 2 | 1 (14 %) |
| 3 altura | 13 | 5 | 6 | 2 (15 %) |
| Central | 12 | 4 | 5 | 3 (25 %) |
| Lateral | 16 | 6 | 6 | 4 (25 %) |
| **Extremo** | **12** | 3 | 4 | **5 (42 %)** |

El Extremo **empeora** respecto de la versión de 92 (era 5 de 13, 38 %) porque el
criterio dado de baja, `WG_004`, era uno de los que sí tenían dato.

**Por peso**, que es la lectura que importa. Reparto del 100 % del perfil de cada
puesto entre criterios que la fuente mide, aproxima o no mide:

| Puesto | Wyscout mide / aprox / **sin dato** | SICS mide / aprox / **sin dato** |
|---|---|---|
| Arquero | 37 % / 47 % / **16 %** | 59 % / 32 % / **9 %** |
| Central | 38 % / 38 % / **24 %** | 31 % / 50 % / **19 %** |
| Lateral | 27 % / 30 % / **43 %** | 39 % / 36 % / **25 %** |
| Mediocentro | 54 % / 17 % / **29 %** | 52 % / 36 % / **12 %** |
| 2 altura | 15 % / 31 % / **54 %** | 20 % / 73 % / **7 %** |
| 3 altura | 32 % / 19 % / **49 %** | 44 % / 41 % / **15 %** |
| **Extremo** | 26 % / 12 % / **62 %** | 26 % / 32 % / **42 %** |
| Delantero | 19 % / 62 % / **19 %** | 64 % / 31 % / **5 %** |

Tres conclusiones que antes no se podían sacar:

1. **El Extremo es el puesto en riesgo, y por su criterio más caro.** El 42 % de
   su perfil no lo mide ninguna fuente de eventos, y el pedazo más grande es
   `WG_014` **Desequilibrio por velocidad, al que el club le puso 15 %** — el peso
   individual más alto del puesto junto con juego interior. Ese criterio necesita
   tracking o GPS (§5.16), no otro proveedor de eventos.

   | | Peso sin dato |
   |---|---|
   | `WG_014` Desequilibrio por velocidad | 15 % |
   | `WG_010` Retornos | 10 % |
   | `WG_008` Conectado en fase defensiva siendo alejado | 7 % |
   | `WG_001` Saber jugar por ambos perfiles | 5 % |
   | `WG_002` Jugar en el sitio | 5 % |

2. **Ponderada, la distancia entre proveedores es enorme, no marginal.** §4.9
   concluyó, contando criterios, que mezclar fuentes solo sumaba 2. Con los pesos
   delante, **Wyscout deja sin dato el 54 % del perfil de 2 altura que SICS cubre
   casi entero (7 %)**, el 49 % del de 3 altura (SICS 15 %) y el 62 % del de
   Extremo (SICS 42 %). Lo que Wyscout aporta y SICS no es 2 % en Central y 2 % en
   Lateral: los despejes. Contar criterios escondía el tamaño real de la
   diferencia, porque los criterios que solo SICS resuelve son justo los que el
   club pondera alto (`SH_004` 20 %, `TH_001` 15 %, `WG_003` 15 %, `TH_005` 12 %).

3. **El 2 altura se sostiene sobre aproximaciones.** Solo el 20 % de su peso cae
   en criterios que SICS mide de verdad; el 73 % son aproximaciones. Su score va a
   ser el más frágil de los ocho aunque su cobertura declarada sea del 93 %.

**La asimetría plantel / mercado sigue en pie:** los criterios sin dato son
"territorio del ojeador", y eso funciona para el plantel propio, que alguien ve
cada semana. Para un jugador en Panamá o Uruguay **no los resuelve nadie**.

Dos lecturas prácticas:

- **Comparar puestos por su score no es comparar lo mismo.** El 0-100 ya es
  relativo a puesto y liga (§5.4), y además está construido sobre fracciones muy
  distintas del perfil: 95 % del delantero, 58 % del extremo.
- **Falta la decisión sobre el peso huérfano**, desarrollada en **§4.13** con las
  dos opciones, el efecto medido en cada puesto y las preguntas concretas para el
  club. Hasta que respondan, la regla es no renormalizar y reportar la cobertura
  ponderada de esta tabla junto a cada score (§5.18).

### 4.11 Las hojas de métricas de `criterios_finales.xlsx`

Las tres hojas `2.Metricas_*` traen una lista de métricas por criterio para
Central, Mediocentro y Delantero. **La columna `SUPER DESTACADAS`, que era lo que
se le pedía al club, está vacía en las tres**: esa parte del encargo sigue
pendiente. Lo que hay en la columna de métricas es la propuesta que se les envió.

Verificado contra las columnas reales de los exports: **139 citas de métrica, y
las 139 resuelven a una columna que existe**. Cuatro necesitan traducción y
conviene fijarla en el diccionario:

| Cita | Columna real | Fuente |
|---|---|---|
| `Balones perdidos en propia mitad` | 2.ª mitad del par `Balones perdidos / propia mitad` | Wyscout |
| `Balones recuperados en mitad adv.` | 2.ª mitad del par `Balones recuperados / mitad adv.` | Wyscout |
| `Indice de Agresividad` | `Aggression Index` | SICS |
| `Xg` | `xG` | ambas |

Los criterios que quedaron **sin métrica** en estas hojas son exactamente
`CB_003`, `CB_007`, `DM_001` y `ST_011` — los cuatro que la definición propia
marca `no mide` en esos tres puestos (§4.8). Es decir: la propuesta enviada al
club **ya respetaba §5.16**, no rellenó esos criterios con proxies.

> **Ojo con leer estas hojas como si fueran un mapeo por proveedor.** Son **una
> sola lista mezclada**: unas métricas están escritas con el nombre de Wyscout en
> español (`Duelos defensivos ganados`) y otras con el de SICS en inglés
> (`Killer Passes`, `Shots from Outside the Box`), a veces dentro del mismo
> criterio — "Juego asociativo" del delantero cita cuatro de Wyscout y cinco de
> SICS. Que un criterio solo cite nombres en español **no significa que SICS no
> pueda medirlo**: casi siempre existe la columna equivalente (`Defensive Duels
> Won`), simplemente no es la que se escribió.
>
> Consecuencia para el diseño por proveedor (§5.1): el modelo de cada proveedor
> **no se obtiene partiendo esta lista por idioma**, sino mapeando cada criterio
> contra el inventario de columnas de ese proveedor. Eso es exactamente lo que ya
> hace `analysis/metricas_por_criterio.py`, que separa `wy` / `csv` / `json`.

### 4.12 Cobertura de los proveedores — respuesta del club (2026-08-30)

Esto cierra dos de las preguntas abiertas más antiguas, y **desmonta la premisa
sobre la que estaba construida la política de dos capas**.

| | Ecuador | Internacional |
|---|---|---|
| **SICS** | LigaPro **Serie A y B** + **Copa Ecuador** | Cobertura global: toda Conmebol, torneos internacionales, ligas europeas |
| **Wyscout** | LigaPro **Serie A y B**, **sin Copa Ecuador** | Cobertura global, y además competiciones "más bajas" — se citan tercera división de Argentina y de Panamá |

Y en los dos casos, **la liga entera, no solo los partidos de la Cato**.

Qué cambia con esto:

- **Cae el argumento que hacía a Wyscout obligatorio para el mercado.** §5.1 decía
  "es la única fuente que llega a las cinco ligas de fuera de Ecuador". Es falso:
  SICS también llega. Por eso la política de dos capas se sustituye por un modelo
  por proveedor (§5.1 reescrito).
- **Las seis ligas del alcance (§1) están cubiertas por ambos.** Uruguay, Colombia,
  Panamá y Venezuela caen dentro de "toda Conmebol".
- **Wyscout gana en profundidad de pirámide.** Las divisiones bajas de Argentina y
  Panamá son mercado real para un club con el 3.º-4.º presupuesto de Ecuador, y
  ahí SICS no está confirmada.
- **SICS gana la Copa Ecuador.** Wyscout no la tiene: los partidos de copa del
  plantel propio solo existen en SICS.
- **Sigue sin confirmarse por escrito el alcance de la licencia.** "Tener
  cobertura" y "tenerlo licenciado" no son lo mismo, y esta respuesta es verbal.
  Tampoco contesta el volumen: siguen en pie el límite de ~45 JSON semanales y la
  duda de si Wyscout permite export masivo por liga (§6).

#### Proveedores nuevos sobre la mesa: SkillCorner y Opta

- **SkillCorner es tracking**, no eventos. Es exactamente el producto que §5.16
  señala como la única salida para los criterios que el dato de eventos no puede
  medir por construcción: coordinación de línea, retornos, jugar en el sitio,
  vigilancias, conectado sin balón, **desequilibrio por velocidad**. Con los pesos
  del club, eso es el 42 % del perfil del extremo, el 25 % del lateral y el 19 %
  del central (§4.10). Es el proveedor con más potencial de mover la aguja, y el
  único que puede.
- **Opta** es otro proveedor de eventos: entra como un modelo más, con su propio
  mapeo. No resuelve los criterios sin dato, pero sí es una tercera lectura
  independiente para calibrar (§5.3).

Ninguno de los dos está contratado. Lo que sí queda fijado es que **el diseño no
puede asumir dos proveedores** (§5.1, §5.8).

### 4.13 El peso huérfano: qué pasa si nadie decide

Es la pregunta abierta más importante que hay hoy, y la única que **se resuelve
sola en la peor dirección si no se plantea**. Esta sección es el material para
llevársela al club (§7.1, punto 1).

**El problema.** El club ponderó los 91 criterios sin tener delante cuáles se
pueden medir. En consecuencia hay peso asignado a criterios que ninguna fuente de
eventos mide. En el extremo son **42 puntos de 100**:

| Criterio del extremo sin dato | Peso |
|---|---|
| `WG_014` Desequilibrio por velocidad | **15 %** |
| `WG_010` Retornos | 10 % |
| `WG_008` Conectado en fase defensiva siendo alejado | 7 % |
| `WG_001` Saber jugar por ambos perfiles | 5 % |
| `WG_002` Jugar en el sitio | 5 % |
| **Total huérfano** | **42 %** |

#### Opción A · renormalizar

Repartir ese 42 % entre lo que sí se mide, en proporción. **Es lo que ocurre por
defecto si nadie decide nada**: se divide cada peso por 0,58 y el resultado vuelve
a sumar 100 %. Nadie elige el reparto, pero el reparto existe:

| Criterio del extremo | Puso el club | Acaba pesando |
|---|---|---|
| `WG_003` Juego interior | 15 % | **26 %** |
| `WG_013` Desequilibrio en estático | 12 % | 21 % |
| `WG_006` Calidad técnica, centro y tiro | 10 % | 17 % |
| `WG_009` Presión tras pérdida | 10 % | 17 % |
| `WG_007` Llegada desde lado contrario | 5 % | 9 % |
| `WG_011` Duelo defensivo | 4 % | 7 % |
| `WG_012` Continuidad en el juego | 2 % | 3 % |

Dos efectos, los dos indeseables:

- **"Juego interior" pasa a valer más de una cuarta parte del score.** El club dijo
  15 %.
- **Los criterios que el club deliberadamente hundió también crecen.**
  "Continuidad en el juego" era el menos importante del puesto con un 2 %, y sube
  a 3 % — un 70 % más en términos relativos.

En una frase: **el ranking deja de ordenar por el perfil que el club pidió y pasa
a ordenar por el perfil que los datos permiten**, sin avisar en ninguna parte. El
extremo rápido que describieron como prioridad —ese 15 %— no puede ni aparecer.

#### Opción B · dejarlo caer

El score se calcula sobre 58 puntos en vez de 100, y el informe declara
"cobertura 58 %". Los pesos se respetan tal como los escribió el club.

Es honesto y es incómodo: un extremo y un delantero (95 % de cobertura) no son
comparables mirando el número solo, y hay que explicar cada vez qué significa un
46 sobre 58.

#### Cuánto cambia en cada puesto

Fidelidad SICS. La última columna es el criterio más pesado del puesto y cuánto
crecería al renormalizar — sirve para ver dónde la decisión es de trámite y dónde
no.

| Puesto | Cobertura | Huérfano | Criterio que más gana |
|---|---|---|---|
| Delantero | 95 % | 5 % | Calidad en la finalización 25 % → 26 % |
| 2 altura | 93 % | 7 % | Ubicación sin balón entre líneas 20 % → 22 % |
| Arquero | 91 % | 9 % | Blocaje, desvío, despeje 25 % → 27 % |
| Mediocentro | 88 % | 12 % | Dar continuidad hacia delante 25 % → 28 % |
| 3 altura | 85 % | 15 % | Ubicación sin balón en MCB 15 % → 18 % |
| Central | 81 % | 19 % | Duelo fuera de la posición 27 % → **33 %** |
| Lateral | 75 % | 25 % | Orientación como próximo 12 % → 16 % |
| **Extremo** | **58 %** | **42 %** | Juego interior 15 % → **26 %** |

**En delantero, 2 altura, arquero y mediocentro se puede renormalizar sin
discusión**: el desplazamiento es de uno a tres puntos. **En central, lateral y
extremo no**: ahí la renormalización reescribe el perfil.

#### Dónde importa, y dónde no

Para el **plantel propio** esto casi no pesa: los criterios sin dato los cubre el
ojeador, que ve al jugador cada semana. **El problema es la búsqueda de mercado**,
donde de un extremo en Panamá o Uruguay nadie va a resolver ese 42 % (§4.10).

#### Qué se le pregunta al club

No "A o B", sino tres preguntas concretas y en este orden:

1. **¿Renormalizar o reportar sobre la cobertura?** Con la tabla de arriba
   delante, para que vean adónde va su 42 %.
2. **¿Quieren repesar el extremo, el lateral y el central sabiendo esto?** Es la
   salida más limpia: rehacer esos pesos con el mapa de cobertura al lado. Sigue
   siendo su criterio, pero informado.
3. **¿Se contrata SkillCorner?** De ese 42 % del extremo, el tracking recupera
   **37 %** — `WG_014` velocidad, `WG_010` retornos, `WG_008` conexión sin balón y
   `WG_002` jugar en el sitio. Solo quedaría fuera `WG_001` "ambos perfiles" (5 %),
   que no es tracking sino saber con qué pie se ejecuta cada acción. **Es la única
   opción que vuelve innecesaria la pregunta** (§4.12).

> **Mientras no haya respuesta**, la regla provisional es la opción B: no
> renormalizar y reportar la cobertura junto a cada score (§5.6, §5.18). Es la
> única que no toma en silencio una decisión que es del club.

### 4.14 El archivo de entrega: criterios × métricas por proveedor

→ **`analysis/UC_Criterios_y_Metricas_por_proveedor.xlsx`**, generado por
`analysis/gen_criterios_metricas.py`. Es **el entregable** de la asignación
criterio → métricas: los 91 criterios del club con las métricas reales de cada
proveedor.

#### La regla que lo distingue de `Metricas_por_criterio.xlsx`

> Para cada criterio y cada proveedor **solo se listan las métricas que
> contribuyen a medirlo**. Si el proveedor no puede medir el criterio, la celda va
> vacía y se explica por qué. Nunca se rellena con métricas que existen pero miden
> otra cosa.

La versión anterior sí las listaba, marcándolas `no mide` en una columna aparte.
El riesgo no es de dato sino de lectura: quien mira la fila ve una lista de
métricas y da el criterio por cubierto. **Se vaciaron 28 celdas** por ese motivo,
y la hoja `Celdas vaciadas` las documenta una por una para que la decisión sea
auditable y reversible.

Los casos más claros de lo que se quitó:

| Criterio | Fuente | Se listaba | Por qué no medía |
|---|---|---|---|
| `DM_006` · `SH_007` · `TH_005` Tiro exterior | Wyscout | `Tiros`, `Tiros a puerta`, `xG` | `Tiros / logrados` es el total; el export no separa dentro y fuera del área |
| `SH_008` · `TH_006` Remate dentro del área | Wyscout | ídem | mismo motivo, al revés |
| `ST_007` Remate de cabeza | Wyscout | `Goles`, `Tiros`, `Duelos aéreos ganados` | Wyscout no identifica la parte del cuerpo |
| `FB_016` · `WG_014` Desequilibrio por velocidad | ambas | `Carreras en profundidad`, `xT from carries` | miden ataque al espacio, **no velocidad**. Haría falta tracking |
| `WG_001` Saber jugar por ambos perfiles | SICS | `Foot` | es el pie declarado del jugador, no el pie con que ejecuta cada acción |
| `CB_010` · `CB_011` · `FB_010` ABP | Wyscout | duelos aéreos, tiros, xG | Wyscout no permite aislar el balón parado del juego abierto |
| `DM_008` · `SH_010` Control del ritmo | Wyscout | pases adelante/atrás/recibidos | el ritmo es tiempo entre acciones, y el export no lo trae |

**Los pesos no intervienen.** No se miraron para hacer la asignación y no están en
el archivo. Que un criterio pese 25 % no lo hace más medible, y empujar métricas
hacia los criterios pesados es la forma más rápida de que el ranking mienta.

#### Corrección de simetría entre proveedores

La revisión cruzó, criterio a criterio, si cuando una fuente usa una métrica la
equivalente directa de la otra estaba puesta. Aparecieron **27 asimetrías**:

- **25 eran omisiones y se corrigieron.** Casi todas la mitad "total" de un par del
  que solo estaba la mitad "éxito" — sin `Passes` no se puede calcular el % de
  acierto que el propio KPI pide. **Es el mismo defecto que se le detectó al mapeo
  del club** (§4.9), y lo teníamos nosotros también en 25 sitios.
- **2 se dejaron a propósito**: en `CB_009` Wyscout tiene `Pases largos`, que es la
  columna exacta del criterio, y en `DM_002` tiene `Duelos por balón perdido`.
  Cuando una fuente tiene mejor columna que la otra, igualarlas empeora la
  medición.

Efecto: Wyscout pasa de 300 a **304** referencias, SICS de 346 a **369**. Las 29
métricas añadidas existen todas en los exports — el generador falla si no.

#### Qué contiene

| Hoja | Qué lleva |
|---|---|
| `Léeme` | la regla, las tres etiquetas, de dónde salen las métricas |
| `Resumen` | los 91 criterios en una vista, con el veredicto por fuente |
| 8 hojas de puesto | métricas, KPI, qué exige el criterio y por qué falla la fuente que falla |
| `Sin dato` | los 16 que ninguna fuente mide, con la causa de fondo |
| `Celdas vaciadas` | las 28, con el motivo |
| `Métricas sin usar` | columnas del export que ningún criterio utiliza |

#### El veredicto, sobre 91 criterios

| | Criterios |
|---|---|
| Alguna fuente **lo mide** | **40** |
| Solo **aproximado** por la mejor de las dos | 35 |
| **Ninguna lo mide** — es del ojeador | 16 |

Son 16 y no 18 porque `CB_006` y `FB_008` (despejes orientados) los aproxima
Wyscout aunque SICS no los tenga: la cuenta de 18 era la de SICS sola (§4.8).

**La hoja `Métricas sin usar` es la contraprueba de que no se escondió nada**: de
las 72 columnas de Wyscout solo quedan **4** sin asignar (las tres de tarjetas
duplicadas y `Pases hacia atrás logrados`), y de las 142 de SICS quedan 29 — casi
todas de penaltis, tiros libres directos y goles por tipo de origen, que ningún
criterio del club menciona.

---

## 5. Decisiones de diseño

1. **Un modelo completo por proveedor** (decisión del 2026-08-30). No se elige un
   proveedor ni se reparten capas entre ellos: **cada proveedor tiene su propio
   sistema de punta a punta** —su mapeo criterio → métricas, sus grupos de
   comparación, sus scores— y todos hablan el mismo idioma de `criterio_id` y de
   pesos. El informe dice con qué modelo se generó.

   Esto sustituye a la política de dos capas (Wyscout para mercado, SICS para
   plantel), que existía por una premisa que el club acaba de desmentir: se creía
   que solo Wyscout llegaba fuera de Ecuador. **SICS también tiene cobertura
   internacional** (§4.12), así que ya no hay una "moneda única" forzada.

   Proveedores contemplados: **SICS** y **Wyscout** hoy; **SkillCorner** y **Opta**
   como posibilidad abierta. Dentro de SICS, el **JSON de eventing es la fuente
   primaria** (cubre ambos equipos, todos los jugadores, y reproduce el CSV); el
   CSV solo se descarga por sus métricas de modelo.

   Lo que esto obliga: nada del pipeline puede asumir un proveedor concreto. El
   proveedor es una dimensión del dato, no una rama del código.
2. **Una métrica, una fuente. Un ranking, un modelo.** Ver §4.3: el mismo jugador
   en el mismo partido tiene 4 regates en Wyscout y 0 en SICS, 11 duelos contra 4.
   Mezclar proveedores dentro de un ranking equivale a premiar o castigar
   jugadores por quién los midió, no por cómo jugaron. **Los modelos por proveedor
   se muestran en paralelo, nunca fusionados en un número.** Todo score lleva
   declarado su proveedor, y la comparación entre ligas se hace con el mismo
   proveedor en los dos lados.
3. **Los partidos de la Cato son el puente de calibración.** Están medidos por
   varias fuentes a la vez, así que permiten cuantificar el sesgo por métrica y
   por puesto —cuánto infla Wyscout los regates, cuánto los duelos— y saber de
   qué tamaño es el problema. Sirve para auditar y para explicar por qué dos
   modelos discrepan sobre el mismo jugador; **no para convertir** un score de un
   proveedor al otro. Un factor estimado sobre la Serie A ecuatoriana no tiene por
   qué valer en Panamá.
4. **Score por criterio, no por métrica suelta.** Cada uno de los 91 criterios
   produce un score **0-100 dentro de puesto y liga**; el score del puesto es la
   media ponderada de sus criterios. Qué significa esa frase, en concreto:

   > Un valor crudo no dice nada por sí solo. "3,2 duelos aéreos ganados por 90"
   > es excelente para un extremo y mediocre para un central; y 82 % de acierto
   > en el pase no vale lo mismo en la Serie A ecuatoriana que en la LPF de
   > Panamá, donde cambian el estilo y el nivel del rival.
   >
   > Por eso cada métrica se convierte primero en su **posición relativa dentro
   > de un grupo de comparación** —los jugadores del mismo puesto, en la misma
   > liga y temporada, con minutos suficientes— y esa posición se expresa en una
   > escala 0-100: 50 es el jugador promedio de ese grupo, 90 está en el 10 %
   > superior. El score del criterio combina sus métricas ya en esa escala.
   >
   > Consecuencia importante: **el 0-100 es relativo a la liga, no absoluto.** Un
   > 85 en Serie B ecuatoriana y un 85 en Primera de Uruguay no son el mismo
   > jugador. Comparar entre ligas es exactamente el trabajo del factor de ajuste
   > por liga y equipo (§5.7), que se aplica *después* y de forma visible en el
   > informe. Nunca se mezclan jugadores de distintas ligas en un mismo ranking
   > sin declarar el factor aplicado.
5. **El sistema entrega dato duro, no valoración.** No produce notas 1-2-3 ni
   emula el criterio del ojeador. La hoja del ojeador **no entra al sistema**:
   se ha confirmado que esos datos no van a estar disponibles aquí. Las dos
   lecturas son independientes y se juntan, si acaso, en la mesa de decisión del
   club, no en el pipeline. El catálogo de criterios sigue siendo el idioma común
   entre ambas.
6. **Cobertura explícita, y ponderada.** Todo informe reporta qué parte del perfil
   quedó efectivamente cubierta por datos. Los criterios que la fuente no mide
   quedan fuera del cálculo y se listan aparte, como criterios que resuelve el
   ojeador. Se reporta **por puesto y por proveedor**, y **en peso, no en número
   de criterios**: con los pesos del club, la cobertura de SICS va del 95 % en
   Delantero al **58 % en Extremo** (§4.10), y la de Wyscout baja hasta el 38 % en
   Extremo. Contar criterios subestima el problema, porque los que faltan no son
   los que el club pondera bajo.
7. **Todo lo configurable es configuración, no código.** Pesos por criterio,
   **el mapeo criterio → métricas de cada proveedor**, factores por liga y por
   equipo, umbrales y filtros viven en archivos de configuración versionados. El
   club los va a cambiar seguido y a lo largo del tiempo: cambiar un peso o mover
   una métrica de un criterio a otro no puede requerir tocar el pipeline, y cada
   informe debe registrar con qué versión de la configuración se generó.
8. **Ingesta agnóstica al medio y al proveedor.** Hoy **todo es por archivo**, y
   así se empieza. Pero SICS y Wyscout podrían abrir API, y pueden entrar
   SkillCorner y Opta, así que la ingesta se diseña sobre dos ejes independientes:

   - **medio**: carpeta de archivos descargados a mano | cliente de API;
   - **proveedor**: SICS · Wyscout · SkillCorner · Opta · el siguiente.

   Interfaz única `obtener(proveedor, partido/jugador) → datos crudos`, con una
   implementación por combinación y el resto del pipeline sin enterarse de cuál se
   usó. Añadir un proveedor debe ser escribir un adaptador de ingesta y un mapeo
   criterio → métricas, **no tocar el scoring**.
9. **Filtros a demanda, no fijos.** Ningún filtro es parte del modelo. Se aplican
   sobre el ranking ya calculado, se activan o desactivan por consulta y se
   pueden agregar otros. Los principales: **edad, costo y pie dominante**; el
   resto (altura, cupo de extranjeros, altitud, lateralidad) queda disponible
   pero apagado por defecto.
10. **Perfiles emergentes, no predefinidos.** No se declara de antemano el
    catálogo de subroles: los perfiles deben salir de los datos. Dos centrales
    pueden ser buenos de formas opuestas y eso será visible en el vector de
    criterios. Se entregan arquetipos por clustering y búsqueda por similaridad
    a un jugador de referencia, con el perfil descrito por sus criterios
    marcados, no por una etiqueta impuesta.
11. **Un solo perfil por puesto, sin distinguir lado.** Lateral y extremo no se
    separan en derecho e izquierdo, igual que en el material del club. El pie
    dominante es un filtro (§5.9), no un puesto distinto.
12. **Todo ranking con incertidumbre.** Muestras chicas ⇒ shrinkage hacia la
    media de liga y puesto; umbral mínimo de minutos para ser evaluable.
13. **Entrega: PDF prioritario, aplicación web después.** El informe en PDF es el
    entregable principal. La app de consulta viene después (Streamlit como opción
    por defecto, revisable si aparece algo mejor) y **se alimenta de la misma
    capa de scoring**: la app no recalcula nada por su cuenta.
14. **Transfermarkt por scraping propio.** Respetando frecuencia y con caché
    local: los datos de mercado cambian lento y no justifican golpear el sitio.
15. **Trazabilidad.** De un score se debe poder llegar al criterio, a las
    métricas que lo componen, a la fuente y al partido.
16. **El vídeo no está en el alcance, y el mapeo se elige en consecuencia**
    (decisión del 2026-08-23). No vamos a analizar vídeo. Eso **no cambia** la
    validez de la definición propia (§4.8), porque nunca dependió del vídeo:
    los 18 criterios que marca `no mide` no son "los que dejamos para el vídeo",
    son los que el dato de eventos **no puede medir por construcción**.

    > El comportamiento correcto no genera evento. Un central bien coordinado con
    > su línea no produce ni un toque, ni un duelo, ni una recuperación. El
    > eventing solo registra dónde está la pelota; lo que pasa lejos de ella es
    > invisible. Eso no se arregla con vídeo: se arregla con **tracking**
    > (XY continuo de los 22), que es otro producto de datos.

    Por eso `Fuente principal = Video` en el Excel del club nunca fue una tarea
    asignada a nosotros: era una forma de decir "esto se resuelve mirando".

    **Los proxies del club para esos criterios no se adoptan como score.** No
    fallan por ruido sino con **sesgo sistemático y en dirección conocida**: a
    `ST_011` (Retorno) el club le asigna recuperaciones y toques en propia mitad,
    y un delantero que baja a asociarse acumula las tres cosas sin hacer un solo
    esfuerzo defensivo. Metido en un 0-100 no añade ruido: desordena el ranking, y
    sube la cobertura declarada sin subir la cobertura real.

    **Sí tienen un lugar, como filtro negativo (§5.9), nunca como puntaje.**
    Pueden falsar, no confirmar: un delantero con cero toques en su propia mitad
    definitivamente no retorna; con muchos, no se sabe. Sirven para levantar una
    bandera, fuera del cálculo y mostrados aparte del criterio para que nadie los
    lea como su medición.

    > **Matiz nuevo (2026-08-30):** esto vale para los proveedores de **eventos**.
    > Con SkillCorner sobre la mesa, "hace falta tracking" deja de ser una frase
    > que cierra el tema y pasa a ser una hipótesis comprobable — y cara, porque
    > el club acaba de poner el 15 % del perfil del extremo justo ahí (§4.10, §4.12).

17. **El mapeo criterio → métricas es revisable, y por proveedor**
    (decisión del 2026-08-30). Se construye un modelo por proveedor asignando a
    cada criterio las métricas de **ese** proveedor. Después se revisa con el
    gerente deportivo, y de esa revisión puede salir que una métrica **cambie de
    criterio** o que **no entre en ninguno**. No es una corrección de errores: es
    parte del ciclo normal del producto.

    Lo que obliga: el mapeo vive en configuración versionada (§5.7), una por
    proveedor, con el `criterio_id` como llave; mover una métrica es editar un
    archivo, no tocar código; y cada informe registra con qué versión del mapeo se
    generó, porque **el mismo jugador puede rankear distinto tras una revisión** y
    hay que poder explicar por qué.

    Corolario: la métrica es el elemento móvil, el **criterio y su peso son el
    esqueleto estable**. Un cambio de mapeo no debe obligar a volver a pedirle
    pesos al club.

18. **Los criterios sin dato son un dato de salida, no un hueco que se rellena.**
    Con pesos ya asignados, cada score va acompañado de la fracción de peso que no
    pudo medirse (§4.10). Ni se inventa un proxy, ni se esconde: se muestra.

    **Regla provisional sobre el peso huérfano, hasta que el club decida (§4.13):
    no se renormaliza.** El score se calcula sobre la cobertura real y se reporta
    junto a ella. Renormalizar por defecto sería tomar en silencio una decisión
    que es del club, y en el extremo convertiría un criterio del 15 % en uno del
    26 % sin que nadie lo haya pedido.

---

## 6. Preguntas abiertas

**Las cuatro primeras son las que bloquean.**

- [ ] **Qué hacer con el peso huérfano** — el de los criterios sin dato.
      **Desarrollada entera en §4.13**, con las dos opciones, el efecto medido en
      cada puesto y las tres preguntas que hay que hacerle al club. Resumen: el
      club puso 42 % del perfil del extremo sobre criterios que ninguna fuente de
      eventos mide, y renormalizar convierte en silencio un 15 % en un 26 %. Se
      resuelve sola en la peor dirección si no se plantea.
- [ ] **¿Se contrata SkillCorner?** Es la única vía para los criterios que el
      eventing no puede medir (§4.12), y el club acaba de ponerles peso alto.
      Mientras no se decida, el extremo y el lateral se evalúan cojos y hay que
      decirlo en el informe.
- [ ] **Completar la parte 2 de `criterios_finales.xlsx`**: la columna
      `SUPER DESTACADAS` está vacía en las tres hojas de métricas (§4.11). Es lo
      que permite podar la lista larga y saber qué mira de verdad el club.
- [ ] **Jugadores de referencia y anti-referencias** por puesto, para validar que
      el ranking los recupera. Pedido desde el 2026-08-18, sin respuesta.

Del proveedor y sus límites:

- [ ] **Confirmar por escrito el alcance de la licencia** de SICS y de Wyscout. La
      respuesta de §4.12 es sobre cobertura, y cubrir no es tener licenciado.
- [ ] ¿Existe **export masivo por liga** en Wyscout, o solo jugador por jugador?
      A 50 s por jugador, un barrido de mercado uno a uno no escala. Con cobertura
      global confirmada, esta pregunta pasa a ser la que decide si la búsqueda de
      mercado es viable.
- [ ] ¿Algún export o la API de Wyscout trae el **desglose de tiros por zona** y
      el **remate de cabeza**? Seis criterios dependen de eso (§4.8), y con pesos
      son 10 % del mediocentro, 20 % del 2 altura y 19 % del 3 altura.
- [ ] ¿**API** en SICS, Wyscout, SkillCorner u Opta? Cambia la ingesta, no el
      resto del pipeline (§5.8).
- [ ] Confirmar con SICS por qué el CSV de J24 trae 12 de 16 jugadores.
- [ ] Criterio para gastar los **45 JSON semanales**: ¿qué partidos se priorizan?
      Con la Copa Ecuador solo en SICS, entra en la cuenta.

Del catálogo:

- [ ] **Confirmar que la baja de `WG_004`** (Extremo · Juego al espacio,
      verticalidad) es deliberada y no un descuido al armar el archivo. Es el único
      criterio que desaparece y era de los que sí tenían dato (§3.2).
- [ ] **Validar el reparto nuevo entre `GK_006` y `GK_007`**: "relación con la
      línea" cambió de criterio (§3.2) y hay que revisar las métricas de ambos.
- [ ] **Validar el mapeo de los tres criterios añadidos desde el PDF**
      (`FB_016`, `WG_013`, `WG_014`): la traducción a métricas la propusimos
      nosotros, no viene del club. Pesan 3 %, 12 % y 15 % de su puesto.

### Resueltas por el club (2026-08-30)

| Pregunta | Respuesta |
|---|---|
| Catálogo y nombres definitivos | Manda `criterios_finales.xlsx`, para los ocho puestos. 91 criterios; baja `WG_004` → §3.2. |
| Ponderación de los criterios | Entregada, los ocho puestos, cada uno suma 100 % → §3.2. |
| Cobertura de SICS en las ligas objetivo | Toda LigaPro Serie A y B, Copa Ecuador, y cobertura internacional global → §4.12. |
| Cobertura de Wyscout en las ligas objetivo | Toda LigaPro Serie A y B (sin Copa Ecuador), cobertura internacional global y divisiones más bajas → §4.12. |
| Decisión de proveedor | **No se elige uno.** Un modelo completo por proveedor, mostrados en paralelo → §5.1. |
| ¿Otros proveedores? | SkillCorner y Opta son posibilidad abierta; el diseño no puede asumir dos → §4.12, §5.8. |
| ¿El mapeo criterio → métricas es definitivo? | No. Se arma por proveedor y se revisa con el gerente deportivo; una métrica puede cambiar de criterio o salir de todos → §5.17. |
| API vs. archivos | Por ahora **todo archivos**; la ingesta debe soportar API sin tocar el resto → §5.8. |

### Resueltas por el club (2026-08-23)

| Pregunta | Respuesta |
|---|---|
| ¿Entra el vídeo en el alcance? | No. No vamos a analizar vídeo. No afecta la validez de la definición propia, y fija qué se hace con los criterios que ninguna fuente mide → §5.16. |
| ¿Es válido usar la definición propia de métricas por criterio? | Sí. Es la que se adopta → §4.8, §4.9. |

### Resueltas por el club (2026-08-14)

| Pregunta | Respuesta |
|---|---|
| Catálogo de criterios (PDF vs. Excel) | Manda el PDF. Las cuatro divergencias quedan corregidas a favor del PDF → §3.2. **Superada el 2026-08-30**: manda `criterios_finales.xlsx`. |
| Ponderación de los criterios | Se asigna libremente y va a cambiar con el tiempo. No es limitante: debe ser fácil de editar → §5.7. |
| Lectura conjunta con el ojeador | No aplica: los datos del ojeador nunca van a estar disponibles aquí → §5.5. |
| Lateral/extremo por lado y subroles | No se distingue por lado; los perfiles se dejan emerger de los datos → §5.10, §5.11. |
| API vs. manual | Hoy todo manual, pero puede abrirse una API: la ingesta debe soportar ambos → §5.8. |
| Factores por liga y equipo | Igual que los pesos: muy cambiantes, deben ser flexibles → §5.7. |
| Transfermarkt | Scraping propio → §5.14. |
| Formato de entrega | Ambos, con el PDF como prioritario; la app probablemente en Streamlit → §5.13. |
| Criterios eliminatorios | No son eliminatorios fijos: filtros a demanda, principalmente edad, costo y pie dominante → §5.9. |

---

## 7. Próximos pasos

**Ya no hay decisión de proveedor que esperar** (§5.1): se construye un modelo por
proveedor. Eso desbloquea casi todo el trabajo técnico, que además nunca dependió
de esa decisión.

### 7.1 Pendiente del club, y tarda

| # | Acción | Por qué |
|---|---|---|
| 1 | **Llevar §4.13 al club.** Está listo para eso: las dos opciones, el efecto medido puesto por puesto y las tres preguntas concretas. No hay que preparar nada más. | El club ya ponderó, pero ponderó sin saber qué se puede medir. Es la decisión que define **qué significa** el score del extremo, y no la podemos tomar nosotros. Además se resuelve sola —y mal— si nadie la plantea. |
| 2 | **Decisión sobre SkillCorner.** Es lo único que convierte en medible el 42 % del extremo (§4.12). | Sin ella, ese puesto se entrega con la mitad del perfil vacía, y es un puesto que el club está mirando. |
| 3 | **Completar la columna `SUPER DESTACADAS`** de las tres hojas de métricas (§4.11), y ampliarla a los cinco puestos que no tienen hoja. | Es lo que permite podar la lista larga. Sin ella construimos el modelo con todo lo que existe, que no es lo mismo que con lo que importa. |
| 4 | **Jugadores de referencia y anti-referencias** por puesto. Pedido el 2026-08-18, sin respuesta. | Sin ellos el ranking se valida contra el vacío. |
| 5 | **Confirmar por escrito la licencia** de SICS y de Wyscout, y si hay API. La cobertura ya está contestada (§4.12); el alcance de la licencia no. | Cubrir y tener licenciado no es lo mismo, y de ahí depende qué se puede descargar de verdad. |
| 6 | **Confirmar la baja de `WG_004`** y el reparto nuevo `GK_006`/`GK_007` (§3.2). | Un criterio menos en el catálogo definitivo debería ser deliberado, no un descuido de armado. |

### 7.2 Empezar sin esperar respuesta

7. ~~**`git init`.**~~ **Hecho el 2026-08-30.** Repositorio local + copia privada
   en `github.com/EioFlc14/uc_scout`. Los insumos de `data/` están versionados
   ahí: si en algún momento entra un colaborador que no deba ver los datos crudos
   de los proveedores, hay que separarlos antes de darle acceso.

8. **Descargar partidos desde ya.** Hoy hay uno. Con ~45 JSON por semana de
   margen, empezar por **todos los partidos de la Cato de la temporada**: son a la
   vez el conjunto de validación (§7.3) y el puente de calibración entre
   proveedores (§5.3). Coste casi cero y gana semanas. La Copa Ecuador solo está
   en SICS (§4.12), así que esos partidos hay que sacarlos de ahí sí o sí.

9. **Parser del JSON** → tabla larga de eventos: evento, tags, jugador, equipo,
   coordenadas **Norm**, período, **minuto absoluto** (el del archivo reinicia por
   tiempo), `idGroup`. Con el filtro de espejos por equipo para no doblar conteos
   (§4.1). Es la base de todo lo demás y no depende de ninguna decisión pendiente.

10. ~~**Migrar catálogo, pesos y mapeo a `config/`.**~~ **Hecho el 2026-08-30**,
    con `analysis/gen_config.py`, que es reproducible y verifica lo que emite:

    | Archivo | Qué lleva |
    |---|---|
    | `config/criterios.yaml` | los 91 criterios con nombre final y **peso**; los 8 puestos suman 1.00 (verificado) |
    | `config/mapeo_wyscout.yaml` | criterio → columnas de Wyscout, con su fidelidad |
    | `config/mapeo_sics.yaml` | criterio → columnas del CSV y referencias al eventing |
    | `config/diccionario_*.yaml` | nombre citado por el club → columna real, por proveedor |
    | `config/pesos_contexto.yaml` | plantilla vacía: factores por liga y equipo, los define el club |
    | `config/filtros.yaml` | filtros a demanda (§5.9), apagados por defecto |

    **Un mapeo por proveedor**, como exige §5.1. Mover una métrica de criterio o
    sacarla de todos es editar el YAML (§5.17). Falta añadir el proveedor que
    entre después —SkillCorner, Opta— como un `mapeo_<proveedor>.yaml` más.

11. ~~**Regenerar los tres Excel de `analysis/`.**~~ **Hecho el 2026-08-30**: los
    tres corren sobre el catálogo de 91 y los nombres finales.

12. **Tabla maestra de jugadores**: SICS id ↔ nombre Wyscout ↔ Transfermarkt id,
    resuelta por nombre + año de nacimiento + club (§4.6). Con más proveedores en
    juego el problema crece, no se encoge: conviene resolverlo con los pocos
    jugadores que hay ahora.

13. **Fórmula de cada criterio**, empezando por los **21 que ambas fuentes cubren
    completos** (§4.7, bloque 1) y priorizando dentro de ellos **por peso**: con
    los pesos del club ya no da igual por cuál empezar. La columna "Cómo se calcula
    (KPI)" de `Metricas_por_criterio.xlsx` es el punto de partida.

### 7.3 La prueba que decide si el mapeo sirve

14. **Calcular los criterios del plantel de la Cato y enseñárselos al cuerpo
    técnico.** Si los números no coinciden con lo que ya saben de sus propios
    jugadores, el mapeo está mal y hay que corregirlo **antes** de tocar el
    mercado. Ahora además tiene un segundo uso: es la sesión donde el gerente
    deportivo mueve métricas de un criterio a otro (§5.17). Necesita exactamente
    los puntos 8 y 9.

> **Recomendación de arranque:** `git init` (punto 7) y el parser (punto 9). El
> parser no depende de nada, opera sobre lo único que hay hoy, y sin él los puntos
> 12, 13 y 14 no existen. En paralelo, el punto 1 —la pregunta del peso huérfano—
> porque el club tarda y porque cambia el significado del entregable.

---

## 8. Estructura del repositorio

**Estado real hoy:** existen `CLAUDE.md`, `data/` (con los insumos sueltos, sin
subcarpetas), `analysis/` y `config/`. Falta todo `src/` y `notebooks/`. El
repositorio está bajo git desde el 2026-08-30, con copia privada en
`github.com/EioFlc14/uc_scout`.

```
uc_scout/
├── CLAUDE.md
├── data/                      insumos actuales (ver §2)
│   ├── raw/<proveedor>/       exports crudos, una carpeta por proveedor
│   ├── interim/               parseado y normalizado
│   └── processed/             jugador × criterio × score × proveedor
├── analysis/
│   ├── catalogo.py                      los 91 criterios y sus pesos (§3.2)
│   ├── metricas_por_criterio.py         definición criterio → métricas (§4.8)
│   ├── gen_cobertura.py                 → Cobertura_Wyscout_vs_SICS.xlsx
│   ├── gen_metricas.py                  → Metricas_por_criterio.xlsx; valida
│   │                                      que toda métrica exista de verdad
│   ├── gen_comparacion.py               → Comparacion_mapeos.xlsx (§4.9)
│   ├── gen_config.py                    → config/*.yaml; verifica lo que emite
│   ├── gen_criterios_metricas.py        → UC_Criterios_y_Metricas_por_proveedor.xlsx
│   ├── Cobertura_Wyscout_vs_SICS.xlsx   qué cubre cada fuente (§4.7)
│   ├── Metricas_por_criterio.xlsx       qué métricas miden cada criterio (§4.8)
│   ├── Comparacion_mapeos.xlsx          las dos opciones de mapeo, comparadas
│   └── UC_Criterios_y_Metricas_por_proveedor.xlsx
│                                         ENTREGABLE: criterio → métricas por
│                                         proveedor, sin pesos y sin relleno (§4.14)
├── config/
│   ├── criterios.yaml              91 criterios por puesto + pesos (§5.7)
│   ├── mapeo_<proveedor>.yaml      criterio → métricas, UNO POR PROVEEDOR (§5.1)
│   ├── diccionario_<proveedor>.yaml  nombre citado → columna real
│   ├── pesos_contexto.yaml         factores por liga y equipo
│   └── filtros.yaml                filtros a demanda (§5.9)
├── src/
│   ├── ingest/                interfaz única: (proveedor × medio)
│   │   ├── base.py            obtener(proveedor, partido/jugador) → crudo
│   │   ├── archivos.py        carpeta de descargas manuales — hoy, todo
│   │   └── api.py             cliente de API — cuando exista
│   ├── metrics/               métricas derivadas del eventing
│   ├── scoring/               criterio → score → ranking, por proveedor
│   └── report/                PDF (prioritario) y app de consulta
└── notebooks/
```

Stack: Python, pandas, Parquet + DuckDB. Streamlit para consulta interna.
PostgreSQL solo si aparece aplicación multiusuario.

### Convenciones

- Métricas normalizadas **por 90 minutos**, salvo porcentajes.
- Umbral mínimo de minutos para evaluabilidad (definir; ~600 de referencia).
- Scores de criterio en escala 0-100, comparables dentro de puesto y liga.
- Coordenadas: usar siempre `startPointNorm`/`endPointNorm`, cancha 105 × 68.
- Nombres de archivo crudo: `{proveedor}_{tipo}_{liga}_{temporada}_{id}.{ext}`.
  Los exports **no contienen su propia identidad** (jugador en Wyscout, equipo y
  partido en el CSV de SICS): el nombre del archivo es metadato, no decoración.
- **Todo score lleva `proveedor` y `version_config`** como parte de su clave
  (§5.1, §5.17). Dos scores del mismo jugador con proveedores distintos son dos
  filas, nunca un promedio.

---

## 9. Bitácora

| Fecha | Nota |
|---|---|
| 2026-09-06 | **Entregable de criterios × métricas por proveedor** (`analysis/gen_criterios_metricas.py` → `UC_Criterios_y_Metricas_por_proveedor.xlsx`) → §4.14. Verificado primero que `260825_TFM_UC_Criterios&Metricas.xlsx` es **idéntico byte a byte** a `criterios_finales.xlsx`: el catálogo no cambia, sigue en 91 criterios. La revisión encontró el problema que había que arreglar: **28 celdas listaban métricas junto a criterios que esa fuente no mide** —`Tiros` total en los cinco criterios de tiro por zona, `Carreras en profundidad` en los dos de velocidad, `Foot` en "ambos perfiles"—. Se vacían y se explica el motivo; quedan documentadas en una hoja aparte. Segundo hallazgo: **27 asimetrías entre proveedores**, de las que 25 eran omisiones —la mitad "total" de un par del que solo estaba la mitad "éxito", sin la cual el KPI no es calculable, el mismo defecto que le detectamos al club en §4.9— y 2 son deliberadas. Corregidas las 25: Wyscout pasa a 304 referencias y SICS a 369, todas verificadas contra los exports. Veredicto sobre 91: **40 los mide alguna fuente, 35 solo aproximado, 16 de nadie**. Los pesos no intervinieron en la asignación ni están en el archivo. |
| 2026-08-30 | **Documentado el peso huérfano** → §4.13, con las dos salidas medidas puesto por puesto. Renormalizar no es neutro: en el extremo convierte `WG_003` de un criterio del 15 % en uno del **26 %**, y sube también los que el club deliberadamente hundió. En delantero, 2 altura, arquero y mediocentro el desplazamiento es de 1-3 puntos y se puede renormalizar sin discusión; en central, lateral y extremo reescribe el perfil. **Regla provisional fijada: no se renormaliza** hasta que el club decida (§5.18), porque hacerlo por defecto es tomar en silencio una decisión que no es nuestra. Anotado que SkillCorner recuperaría 37 de esos 42 puntos del extremo. |
| 2026-08-30 | **Catálogo, mapeos y Excel migrados a 91 criterios, y `config/` creado.** `analysis/catalogo.py` se regeneró desde `criterios_finales.xlsx` y ahora lleva también **los pesos** (los 8 puestos suman 1.00, verificado) y la trazabilidad de los renombres; `WG_004` sale del mapeo y queda comentado con el motivo. Los tres Excel regenerados: **Wyscout 83 completa / 6 parcial / 2 nula, SICS 78 / 12 / 1**, ventaja WY 12 · SICS 7 · empate 71; fidelidad **WY 25/30/36, SICS 34/39/18**; bloque 4 pasa de 40 a 39 criterios; coincidencia entre mapeos 9 idénticos / 58 alta / 17 media / 16 baja. Nuevo `analysis/gen_config.py` → `config/` con **un mapeo por proveedor** (§5.1), los dos diccionarios y las plantillas de contexto y filtros. Repositorio bajo git, copia privada en `github.com/EioFlc14/uc_scout`. |
| 2026-08-30 | **Un modelo por proveedor, no un proveedor elegido.** El club confirma que **SICS y Wyscout tienen cobertura internacional global**, no solo LigaPro (SICS suma Copa Ecuador, Wyscout suma divisiones bajas de Argentina y Panamá) → §4.12. Eso desmonta la premisa de la política de dos capas —"solo Wyscout llega fuera de Ecuador"— y se sustituye por **un sistema completo por proveedor**, mostrados en paralelo y nunca fusionados → §5.1. Entran como posibilidad **SkillCorner** (tracking: el único que puede medir los criterios que el eventing no mide) y **Opta**. La ingesta se rediseña sobre dos ejes, proveedor × medio; hoy todo por archivo, API cuando exista → §5.8. Y el mapeo criterio → métricas pasa a ser **revisable con el gerente deportivo**: una métrica puede cambiar de criterio o salir de todos, así que vive en configuración versionada, una por proveedor → §5.17. |
| 2026-08-30 | **Catálogo definitivo y ponderado: `criterios_finales.xlsx`.** Manda sobre el PDF. Quedan **91 criterios**: baja `WG_004` (Extremo · Juego al espacio, verticalidad), id quemado, y **empeora la cobertura del extremo** porque era de los que sí tenían dato. Siete renombres, dos de fondo: "relación con la línea" pasa de `GK_007` a `GK_006`, y `SH_002` se llama ahora "Continuidad en el juego" (sin reabrir `SH_011`) → §3.2. **Los ocho puestos vienen ponderados y cada uno suma 100 %**, no solo los tres priorizados. La parte 2 del encargo —marcar métricas destacadas— quedó en blanco → §4.11. |
| 2026-08-30 | **Cobertura recalculada en peso, no en número de criterios** → §4.10. Es un cambio de lectura, no de dato: contar criterios escondía el tamaño del problema. Con los pesos del club, SICS deja sin dato el **42 % del perfil del extremo** —y el pedazo mayor es `WG_014` Desequilibrio por velocidad, al que el club le puso **15 %**, que necesita tracking— frente al 5 % del delantero. Wyscout deja sin dato el 62 % del extremo, el 54 % del 2 altura y el 49 % del 3 altura; lo único que aporta y SICS no son 2 % de despejes en central y lateral. La conclusión de §4.9 de que mezclar fuentes "solo suma 2 criterios" era cierta contando y engañosa pesando: los criterios que solo SICS resuelve son justo los que el club pondera alto. |
| 2026-08-30 | Verificadas las hojas de métricas de `criterios_finales.xlsx`: **139 citas, las 139 resuelven a una columna real**; cuatro necesitan traducción (`Balones perdidos en propia mitad`, `Balones recuperados en mitad adv.`, `Indice de Agresividad`, `Xg`) → §4.11. Los cuatro criterios que quedaron sin métrica son exactamente los que la definición propia marca `no mide`: la propuesta ya respetaba §5.16. Corregido un error de rótulo que venía del 2026-08-15: el JSON tiene **85 tags distintos**, no 171; 171 es el número de combinaciones evento-tag → §4.1. |
| 2026-08-23 | **Vídeo fuera del alcance, y definición propia adoptada.** Confirmado que no vamos a analizar vídeo. No cambia la validez de la definición propia: los 18 criterios que marca `no mide` no dependían del vídeo sino que **el dato de eventos no puede medirlos por construcción** —el comportamiento correcto no genera evento; harían falta tracking o GPS, no otra forma de mirar—. Se decide **no adoptar los proxies del club** para esos criterios (fallan con sesgo sistemático, no con ruido: los de `ST_011` premian al delantero que baja a asociarse) y dejarlos como filtro negativo fuera del score → §5.16. |
| 2026-08-23 | Comparadas las **dos opciones de mapeo** criterio → métricas (`analysis/gen_comparacion.py` → `Comparacion_mapeos.xlsx`) → §4.9. Los diccionarios de traducción cubren el 100 % de las citas del club. El desacuerdo es de reparto, no de inventario: de 42 asignaciones de Wyscout que solo tiene el club, 41 la propia también las usa en otro criterio. Hallazgo accionable: **39 de las 60 métricas que solo tiene la propia son la mitad "éxito" de un par que el club citaba solo como total**, así que varios KPI que el propio mapeo del club recomienda no son calculables con las métricas que él lista. Coincidencia: 10 idénticos, 59 alta, 17 media, 16 baja; el Extremo es el puesto con menor solapamiento (43 %). |
| 2026-08-23 | Documentada la **asimetría de cobertura plantel / mercado** (§4.10): los criterios sin dato los cubre el ojeador para los jugadores propios, pero para un jugador de Panamá o Uruguay no los cubre nadie. Un extremo se evalúa con el 62 % de su perfil y un delantero con el 92 %. Consecuencia: los pesos hay que pedirlos con el mapa de cobertura delante (§7.1, punto 3). Corregida la fidelidad de SICS en §4.8: **34 / 40 / 18**, no 35 / 39 / 18. |
| 2026-08-14 | Definición inicial del alcance: perfiles ponderados por puesto, traducción eventing → criterios, 6 ligas, ajuste por liga/equipo, enriquecimiento Transfermarkt. |
| 2026-08-14 | Aclarado por el club: la escala 1-2-3 pertenece al ojeador que ve el partido en persona, y esa hoja **nunca va a estar disponible** en este sistema. Entregamos solo dato duro sobre los mismos criterios; las columnas 1/2/3 se descartan al parsear. |
| 2026-08-14 | Respondidas 8 preguntas abiertas (ver tabla en §6): pesos y factores flexibles y editables, sin distinción por lado, perfiles emergentes, ingesta manual pero preparada para API, scraping propio de Transfermarkt, PDF prioritario + app, filtros a demanda (edad, costo, pie). |
| 2026-08-18 | Reordenados los próximos pasos (§7) separando lo que depende de respuestas externas de lo que no. Verificado que la ventaja por proveedor **no cambia por puesto**: SICS gana en los ocho, así que la regla "un proveedor por puesto" degeneraría en fuente única. Matizado `Claims` (`GK_002`): la métrica existe pero con 1-2 eventos por partido solo sirve como acumulado de temporada, así que baja a "aproxima". |
| 2026-08-18 | Escrita la **definición propia criterio → métricas** (`analysis/metricas_por_criterio.py` → `Metricas_por_criterio.xlsx`), construida desde el inventario real de columnas y no traduciendo el mapeo del club. El generador valida que las 959 referencias a métricas existan. Fidelidad: Wyscout mide 26 / aproxima 30 / no mide 36; SICS mide 35 / aproxima 39 / no mide 18. Detectadas columnas reales que el mapeo del club no usaba y que sí miden el criterio — entre ellas `Claims`, que contradice su propia nota de que el juego aéreo del arquero no era medible. |
| 2026-08-18 | **Corregido un fallo de método del análisis de cobertura:** verificaba que las métricas citadas existieran en el export, no que midieran el criterio. Con la corrección, el bloque "solo SICS" pasa de 0 a 8 criterios — seis por zona o tipo de remate, que el export de Wyscout no separa. Añadidas las hojas `Necesitan coordenadas` (22 criterios dependen del eventing) y `Escenario mixto` (mezclar las dos fuentes suma solo 2 criterios sobre usar SICS sola). |
| 2026-08-15 | Añadida a la comparación la distinción "qué se resuelve solo con datos" (hoja `Solo datos`): 29 criterios completos con ambas fuentes, 4 solo con Wyscout, 0 solo con SICS, 38 con reservas, 21 a vídeo. Verificado el desglose de `playerFrom`: el 18 % sin jugador es casi todo espejos y fases de equipo; los huecos reales son `Pressure` (31 de 31 sin atribuir) y el 35 % de recuperaciones marcadas `asSOLO`, que el propio CSV de SICS tampoco reparte. Fijada la política de dos capas para no mezclar proveedores en un mismo ranking (§5.1-5.3). |
| 2026-08-15 | **Catálogo cerrado: manda el PDF.** Añadidos `FB_016`, `WG_013` y `WG_014` (los criterios de desequilibrio que el Excel había perdido o fusionado); retirados `WG_005` y `SH_011`; `ST_010` consolidado en `ST_009`. Quedan 92 criterios. Regenerado el Excel de cobertura desde `analysis/gen_cobertura.py`. Los tres criterios añadidos llevan mapeo propuesto por nosotros, marcado como tal y pendiente de validar. |
| 2026-08-15 | Generado `analysis/Cobertura_Wyscout_vs_SICS.xlsx`: qué cubre cada proveedor por separado, criterio por criterio, validado contra las columnas reales de los exports. Wyscout 84 criterios completos / SICS 79; empate en 72 de 92. Único hueco real de SICS: no tiene despejes. Único de Wyscout: no entrega contexto espacial. |
| 2026-08-15 | Auditoría de los 5 archivos de `data/`. Marco del club: 8 puestos, 92 criterios, escala 1-3, sin pesos. El mapeo criterio → dato ya existe (`Correspondencias DB`, 868 filas). Verificado que el JSON de eventing reproduce exactamente el CSV de SICS (12 jugadores × 5 métricas, coincidencia total) y que el CSV viene incompleto (12 de 16 jugadores). Verificadas diferencias irreconciliables entre Wyscout y SICS en duelos, regates y pases recibidos. |
