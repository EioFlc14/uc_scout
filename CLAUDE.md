# UC Scout — Sistema de scouting y evaluación por datos

Documento de seguimiento del proyecto. Es la fuente de verdad del alcance, de las
fuentes de datos y de las decisiones tomadas. Actualizarlo cuando cambie algo, no
al final.

**Cliente:** CD Universidad Católica (Quito, Ecuador). Club profesional de Serie A
ecuatoriana, 3.º–4.º presupuesto del país.
**Estado:** auditoría de datos hecha sobre las muestras de `data/` · catálogo de
criterios **cerrado** (91 criterios) y **ponderado por perfil**
(`260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx`, **12 perfiles sobre 8
puestos**) · definición propia criterio → métricas adoptada, **por proveedor** y
revisable · cobertura de proveedores confirmada por el club · **`config/` en YAML
generado y verificado, ahora con `perfiles.yaml`** · repositorio bajo git ·
**implementación en curso: ingesta (SICS JSON y CSV, Wyscout), minutos, puestos,
tabla maestra, recetas JSON verificadas, métricas derivadas del JSON,
indicadores de todos los criterios medibles en los dos proveedores y motor de
scoring de punta a punta, pipeline en lote, liga sintética de demostración y
dashboard Streamlit, línea base del componente de ML (opción B), puesto por
sistema + casilla para los dos equipos, comparación de proveedores lado a lado,
trazabilidad hasta el partido, Transfermarkt con filtro de costo y ajuste por
liga y equipo listo para los factores del club, **datos reales de liga entera
(CSV de temporada de SICS de 14 países, 27 liga × temporada, 7.814 evaluables) y
568 exports de Wyscout de los 16 planteles de Serie A y 3 de Argentina 2.ª,
parser del export de liga entera de Wyscout e informe del plantel para el cuerpo
técnico, y Wyscout de liga entera para las siete ligas del alcance, y componente de
ML del TFM decidido y medido (autoencoder, métrica aprendida y red contrastiva)**,
137 tests en verde** (§7.2, puntos 10 a 25). Falta: la
re-exportación de Diego con menos de 400' (§2), las respuestas del club (factores de
liga, posiciones), las sesiones con el cuerpo técnico (§7.3) y redactar la parte de
ML de la memoria del TFM. SICS se usa solo con el CSV: no se esperan los JSON (§6)
**Última actualización:** 2026-11-15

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
Venezuela 1.ª y **Argentina 2.ª (Primera Nacional)**, que faltaba en esta lista
aunque ya se trataba como mercado (§4.12; añadida el 2026-10-31).
**Paraguay 1.ª y Perú Liga 1** se suman el 2026-11-28: las añadió el club al dar los
factores de liga, porque está valorando jugadores de esas ligas. Tienen datos de
los dos proveedores: SICS (CSV de Apertura y Clausura 2026) y Wyscout (export de
liga de Diego, `TorneoXTorneo`, bajado ese día).

**Solo esas nueve ligas entran al sistema** (decisión del autor, 2026-11-28): las que
tienen peso del club en `config/pesos_contexto.yaml` (`solo_ligas_con_factor: true`).
Lo demás descargado —SICS de Bolivia, Brasil B y C, Chile, Argentina Primera y
Centroamérica, y las competiciones sueltas de la carrera de cada jugador en
Wyscout— se queda en `data/raw/` pero no se puntúa ni sale en el dashboard. Sumar
una liga es darle factor.

**Contexto académico (2026-09-27):** el proyecto es el **Trabajo de Fin de Máster
de una maestría en inteligencia artificial aplicada al deporte**. Por eso el
sistema **debe incluir un componente de machine learning o redes neuronales**, y
ese componente es lo central del trabajo, no un añadido. Qué componente es
sigue abierto (§6). Tiene que respetar las reglas de §5: no fusionar
proveedores, no convertir scores entre ellos, no inventar dato donde no lo hay.

---

## 2. Insumos actuales (`data/`)

| Archivo | Qué es |
|---|---|
| `260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx` | **La fuente de verdad: el catálogo definitivo, sus pesos y sus perfiles.** 5 hojas. Manda sobre todos los anteriores (§3.2, §3.4). Recibido el 2026-09-20 en **dos descargas**; en `data/` está la segunda, modificada el 2026-09-20 16:58. **Las dos traen exactamente los mismos criterios, perfiles y pesos**: la única celda distinta es el rótulo `TOTAL` del Mediocentro, que la segunda dejó en blanco (§3.4). |
| `260825_TFM_UC_Criterios&Metricas.xlsx` | La entrega anterior del mismo archivo, sin perfiles. **Superada.** Sus pesos ya no describen a ningún perfil en Central, Lateral, Extremo y Delantero (§3.4). |
| `criterios_finales.xlsx` | **Idéntico byte a byte al anterior** (mismo MD5, verificado el 2026-09-06). No es una versión distinta. **Superado** también. |
| `INDICADORES POR PUESTO ESPECÍFICO UC.pdf` | Los criterios de scouting del club, por puesto. 10 diapositivas, autor Yerai Canales Mena, 2026-08-10. **Superado.** |
| `Datos_Scouting_Wyscout-SICS.xlsx` | Mapeo criterio → métricas de cada fuente + KPIs + cobertura. 9 hojas. |
| `Player stats A. Londoño - Wyscout.xlsx` | Muestra de export Wyscout: 1 jugador, 188 partidos, 72 columnas. |
| `SICS.tv-players J24.csv` | Muestra de export SICS por partido: 12 jugadores, 142 columnas. |
| `LIBERTAD FC - UNIVERSIDAD CATOLICA.json` | Muestra de eventing SICS: 1 partido, 3.081 eventos, ambos equipos. |

**Descargas reales en `data/raw/`** (2026-10-11, carpeta compartida de Drive; §7.2
punto 21):

| Carpeta | Qué es |
|---|---|
| `data/raw/sics/sics_temporada_*.csv` | **CSV de temporada de SICS, liga entera**: LigaPro Serie A 2026 (16 equipos, 463 jugadores con minutos), Serie B 2026 (12, 353), Liga Profesional Argentina 2026 Apertura (30, 763) y Clausura (30, 714). Una fila por jugador × equipo con los totales de la temporada; mismas 142 columnas que el CSV por partido. **El archivo de Drive "Argentina 2 Div Clausura" es de Primera**: trae los mismos 30 equipos que la Apertura. |
| `data/raw/wyscout/<equipo>/` | **117 exports "Player stats" de Wyscout**, por plantel: Universidad Católica 27, Barcelona 33, Aucas 28, Delfín 29. Carrera completa de cada jugador (2015-2026); LigaPro 2026 son 1.686 filas. Solo 4 de los 16 equipos: **no sirve como grupo de comparación de liga**. *Superado el 2026-10-25: ya están los 16 (tabla siguiente).* |

Se van a seguir sumando JSON, CSV por partido y exports de Wyscout: el pipeline
acepta los tres tipos a la vez (§7.2 punto 21).

**Segunda descarga, 2026-10-25** (misma carpeta de Drive; §7.2 punto 22). La copia
íntegra del Drive, con su árbol, queda en `data/raw/_drive/` (631 archivos, sin
`Presentaciones`); lo que el pipeline lee se copia desde ahí con la convención de §8.

| Origen en Drive | Qué es | Dónde queda |
|---|---|---|
| `Data_SICS/CSV` (30) | **CSV de temporada de 14 países**. Los 4 de Ecuador y Argentina son los mismos de antes (mismo MD5). **Los 26 nuevos vienen con la interfaz en español**: encabezados traducidos y reordenados, posiciones y pie en español → `config/sics_csv_es.yaml` | 23 en `data/raw/sics/` (27 en total) |
| ↳ fuera del pipeline | `Panama 1 Div Clausura` (2 equipos, 31 jugadores), `Paraguay 2 Div` (5 equipos) y `Peru 2 Div` (otro export: 18 columnas, solo goles y tarjetas). Ninguno sirve como grupo de comparación | solo en `_drive/` |
| `Data_SICS/JSON` | vacía; llegan ~20 JSON | — |
| `Data_WyScout/Descargas_DJ` | **exports "Player stats" por jugador**: los **16 planteles de Serie A 2026** (462) y 3 de Argentina 2.ª: Acassuso, Agropecuario, All Boys (106). Los 4 planteles de antes, idénticos | `data/raw/wyscout/<plantel>/` (568) |
| `Data_WyScout/Descargas_UC` | **exports de liga entera de Wyscout** ("Stalin"): una fila por jugador con totales, /90 y % de temporada, 113-115 columnas, más valor de mercado, contrato, altura y pasaporte. 2026: Ecuador A y B, Argentina A y B, Chile, Colombia, Paraguay, Uruguay, Venezuela; también 2025 (más Brasil A y B) y 2024. **Las de 2026 son una foto de fin de mayo** (máx. 15 partidos). Mezcla además **listas del club**: `2da Altura`, `Jugadores Ofrecidos 2024/2025`, `Lista 2025`, `Otras Ligas 2026`, `Jugadores San Antonio 2024` | solo en `_drive/`: **otro formato, sin integrar** (§6) |
| `Data_EA&FM` | **EA FC**, no FM: `eafc_15-24` (180.021 cartas FIFA 15-24; Ecuador como `Liga Pro` desde FIFA 21) y tres de EA FC 26 (`v1` y `v2` son la misma base de 16.228 con otro formato; `v3`, 18.405 al estilo sofifa). Ratings del videojuego, no datos de partido | solo en `_drive/`: **sin integrar** (§6) |

**Tercera descarga, 2026-10-31: exports de liga de Wyscout de Diego**
(`Data_WyScout/Descargas_DJ/TorneoXTorneo`, subidos el 2026-10-27; §7.2 punto 24).
Un export de liga entera por país, con la **misma plantilla de 115 columnas que los
de Stalin**: siguen faltando las 16 columnas de `no_disponibles`. Se bajaron solo
las siete ligas del alcance (§1) y son la base de Wyscout en todas, Ecuador A
incluida, para tener un solo estándar.

| Rasgo | Qué es |
|---|---|
| Período | **Últimos 12 meses** (~2025-10-27 → 2026-10-27), no la temporada: medido contra los exports por jugador, el 85 % de los minutos encaja con esa ventana y solo el 55 % con LigaPro 2026. Los minutos son solo de esa liga, sin copas |
| `_v1`, `_v2`, `_v3` | **Cortes por edad** (Wyscout no exporta más de ~490 filas): en Ecuador A, 16-30 y 30-41. Los de la edad del corte salen en los dos, idénticos (43 en Ecuador A) |
| Equipo | El club **actual** del jugador. Por eso aparecen descendidos y ascendidos de 2025 y jugadores que ya se fueron, con sus minutos en esa liga |
| Mínimo de minutos | **400'**: por debajo, Wyscout deja vacías todas las métricas (en Panamá y Argentina 2.ª, 45') |

Ligas descargadas del Drive: Ecuador A y B, Uruguay, Colombia, Panamá, Venezuela,
Argentina 2.ª y, desde el 2026-11-28, Paraguay y Perú,
en `data/raw/wyscout_liga/` como `wyscout_liga_<LIGA>_2026_2026-10-27_v<n>.xlsx`.
El resto de países de la carpeta, fuera del alcance, no se bajó.

**Cuarta descarga, 2026-12-05: `CSV_Actualizado`** (subida por Diego el 2026-12-04,
una carpeta en `Data_SICS` y otra en `Data_WyScout/Descargas_DJ`; copia íntegra en
`data/raw/_drive/…/CSV_Actualizado/`).

| Proveedor | Qué trae | Dónde queda |
|---|---|---|
| SICS (15 CSV) | Las mismas ligas, con más fechas jugadas (mismos equipos, más minutos), y **por fin la Argentina 2.ª de verdad**: Primera Nacional, 36 equipos, 1.084 filas → `sics_temporada_ARGENTINA-PRIMERA-NACIONAL_2026_completa.csv`, con alias de SICS en `pesos_contexto.yaml`. Ecuador A y B llegan ahora con la interfaz en español. **Panamá no tiene datos en SICS** (confirmado el 2026-12-05): solo Wyscout | sustituyen a los de `data/raw/sics/` |
| Wyscout (10 xlsx) | Un archivo por liga, sin cortes por edad, `corte` 2026-12-04. Misma plantilla de 115 columnas (siguen faltando las 16). **Parece la temporada 2026, no 12 meses**: cada liga trae exactamente sus equipos (Ecuador B 12, no 16) y ya no los descendidos de 2025 — sin verificar contra el calendario. **El mínimo de 400' sigue**, y ahora también en Panamá (antes 45'): Panamá baja de 400 a 274 evaluables. **Es de Wyscout y se acepta** (2026-12-05): por debajo no calcula ni /90 ni %, y esos jugadores no se puntúan en Wyscout | sustituyen a los de octubre en `data/raw/wyscout_liga/` (los de octubre siguen en `_drive/…/TorneoXTorneo`) |
| ↳ Argentina 2.ª | El primer archivo (2026-12-04) era un solo corte por edad (16-24, 438 filas). **Diego lo resubió completo el 2026-12-05** (1.138 filas, 16-44 años, 36 equipos), también con el mínimo de 400' (antes 45'): 1.042 → 801 evaluables | `wyscout_liga_ARGENTINA-SERIE-B_2026_2026-12-05_v1.xlsx`; el parcial queda en `_drive/` como `_solo16-24` |

**Faltan respecto de lo anunciado:** SICS de **México** (ninguna división), **Brasil
1.ª**. Argentina 2.ª llegó el 2026-12-04; **Panamá no existe en SICS** (2026-12-05).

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

#### Qué posición de Wyscout va a cada puesto del club

Fuente: `config/puestos.yaml` (sección `wyscout`), que es lo que usa el sistema;
esta tabla es su foto del 2026-10-31. **"A validar"** = traducción nuestra, sin
confirmar por el club. Cambiar una es editar el YAML.

| Puesto del club | Códigos de Wyscout | Qué son | A validar |
|---|---|---|---|
| **Arquero** | `GK` | arquero | — |
| **Central** | `CB` · `LCB` · `RCB` · `LCB3` · `RCB3` | central; izquierdo / derecho; izquierdo / derecho de una línea de 3 | — |
| **Lateral** | `LB` · `RB` | lateral izquierdo / derecho | — |
| | `LB5` · `RB5` | lateral de una línea de 5 | sí |
| | `LWB` · `RWB` | carrilero izquierdo / derecho | sí: ¿lateral o extremo? |
| **Mediocentro** | `DMF` | pivote único | — |
| | `LDMF` · `RDMF` | doble pivote | sí: ¿mediocentro o 2 altura? |
| **2 altura** | `LCMF3` · `RCMF3` | interior de un medio de 3 (el 4-3-3 del club) | — |
| | `LCMF` · `RCMF` | medio centro de un medio de dos | sí |
| **3 altura** | `AMF` | mediapunta central, entre líneas | — |
| **Extremo** | `LW` · `RW` · `LWF` · `RWF` | extremo; extremo adelantado del tridente | — |
| | `LAMF` · `RAMF` | mediapunta abierto | sí: ¿extremo o 3 altura? |
| **Delantero** | `CF` | delantero centro | — |
| | `SS` | segundo delantero (aún no visto en los datos) | sí: ¿delantero o 3 altura? |

Cómo se elige el puesto de un jugador en la temporada:

- **Export por jugador** (partido a partido): cada partido aporta sus minutos al
  puesto de su código; si trae varios, a partes iguales. El puesto de la temporada
  es el de más minutos (§5.21).
- **Export de liga** (una fila por jugador): la columna trae hasta tres códigos y
  **manda el primero**, que es su posición principal: coincide con el puesto de más
  minutos en el 93 % de 331 jugadores de Serie A cotejados con su export por
  jugador (verificado el 2026-10-31). Repartir entre los tres acertaba el 82 % y
  sesgaba hacia 2 altura: en un empate Mediocentro / 2 altura ganaba el orden
  alfabético.

SICS tiene su propia tabla en el mismo archivo (`sics_csv`, más `config/formaciones_sics.yaml`
para el JSON). Allí **no existe el 2 altura**: su posición detallada no distingue
interior de pivote, y todo cae en Mediocentro (§6).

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

### Catálogo: manda `260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx`

> **Decisión del club: el catálogo definitivo, con sus nombres, es el de
> `260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx`** (2026-09-20). Donde se aparta
> del PDF —en el nombre de un criterio o en su existencia— manda el archivo.
> Sustituye a la decisión del 2026-08-30 ("manda `criterios_finales.xlsx`"), que a
> su vez sustituyó a la del 2026-08-15 ("manda el PDF"), la que fijó los ids y las
> correcciones sobre el Excel de mapeo.
>
> **La lista de criterios no cambió:** los 91 criterios, sus nombres y su orden son
> idénticos a los de `criterios_finales.xlsx` — verificado criterio por criterio, y
> el generador de `config/` lo comprueba en cada corrida. Lo que el archivo nuevo
> trae son **los perfiles y sus pesos** (§3.4).

El archivo tiene 5 hojas: `Instrucciones`, `1.Criterios` (los ocho puestos con su
peso) y tres hojas `2.Metricas_*` (Central, Mediocentro, Delantero) con la lista
de métricas propuesta por criterio.

**El club respondió la parte 1 —los pesos— para los ocho puestos**, no solo para
los tres priorizados que pedía la instrucción. La parte 2 (marcar en la columna
`SUPER DESTACADAS` las métricas que de verdad les importan) quedó en blanco en las
tres hojas, y **ya no se va a rellenar: queda descartada** (§4.11). La priorización
del club se expresa en los pesos por criterio, no en una lista de métricas.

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

> **Los pesos ya no viven aquí.** La ponderación única por puesto del 2026-08-30
> quedó **sustituida** por los 12 perfiles: cada uno es su propio vector de pesos, y
> en Central, Lateral, Extremo y Delantero el club reescribió también el primero.
> Todo lo relativo a pesos está en **§3.4**.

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

### 3.4 Perfiles por puesto

> **Decisión del club (2026-09-20): cada puesto tiene uno o más perfiles, y un
> perfil es un vector de pesos.** Mismos criterios, mismo orden, distinto reparto
> del 100 %. Lo que antes era "la ponderación del puesto" pasa a ser "la
> ponderación de un perfil del puesto".

**Hay 12 perfiles sobre los 8 puestos.** Cuatro puestos tienen dos perfiles y
cuatro tienen uno solo — y eso **es definitivo, no un pendiente**: el club decidió
que esos cuatro no se subdividen.

| Puesto | Perfiles | `perfil_id` |
|---|---|---|
| Central | Central de área · Central de espacios | `central_area` · `central_espacios` |
| Lateral | Lateral defensivo · Lateral ofensivo | `lateral_defensivo` · `lateral_ofensivo` |
| Extremo | Extremo de juego · Extremo profundo | `extremo_de_juego` · `extremo_profundo` |
| Delantero | Delantero de posición · Delantero de movilidad | `delantero_posicion` · `delantero_movilidad` |
| Arquero | — | `arquero` |
| Mediocentro | — | `mediocentro` |
| 2 altura | — | `dos_altura` |
| 3 altura | — | `tres_altura` |

Los `perfil_id` van en **minúscula**, deliberadamente: un `criterio_id` es siempre
mayúscula (`WG_014`), así que nunca se pueden confundir ni colisionar.

#### Qué se verificó, celda por celda

- Los 12 perfiles usan **exactamente los criterios de su puesto**, con el mismo
  texto y el mismo orden. Los 12 vectores mapean 1:1 a los `criterio_id`
  existentes: sin duplicados, sin faltantes, sin criterios nuevos.
- **Los 12 suman exactamente 1.00.**
- El catálogo sigue en **91 criterios**. Un perfil no añade, quita ni renombra
  ningún criterio.
- `Instrucciones` y las tres hojas `2.Metricas_*` son **idénticas byte a byte** a
  las de `criterios_finales.xlsx`. Todo el cambio está en la hoja `1.Criterios`,
  que pasa de 21 a 43 filas: el segundo bloque de perfiles arranca en la fila 24.
- **La segunda descarga del 2026-09-20 no cambia nada del contenido.** Comparadas
  las dos celda por celda, las cinco hojas: **una sola diferencia**, y es de
  rótulo —`E21`, la etiqueta `TOTAL` de la columna del Mediocentro, sustituida por
  tres espacios; la fórmula de suma de al lado (`F21`) sigue intacta—. Ni un peso,
  ni un criterio, ni un perfil distinto. Lo demás que cambia en el archivo es
  metadato: fecha de modificación, posición de la ventana y renumeración de
  estilos.

> Ese rótulo borrado sí **rompía la verificación de `gen_config.py`**, que cerraba
> cada bloque de perfiles al encontrar la palabra `TOTAL` en su propia columna.
> Corregido: la fila de cierre se localiza ahora mirando la fila entera, y una
> celda con solo espacios se trata como vacía. Borrar un rótulo suelto ya no puede
> tumbar la lectura del catálogo.

#### El primer perfil NO es la ponderación anterior

Es lo que más importa de esta entrega, y es fácil pasarlo por alto: en los cuatro
puestos que ganaron perfil, **el club reescribió también los pesos del primero**.

| Puesto | Criterio | Antes | Perfil 1 | Perfil 2 |
|---|---|---|---|---|
| Central | `CB_005` Duelo fuera de la posición | 27 % | **7 %** | 27 % |
| Central | `CB_004` Duelo en la posición | 17 % | **23 %** | 10 % |
| Central | `CB_001` Defensa de área | 7 % | **15 %** | 5 % |
| Central | `CB_007` Vigilancias ofensivas | 7 % | 5 % | **15 %** |
| Extremo | `WG_014` Desequilibrio por velocidad | 15 % | **7 %** | **23 %** |
| Extremo | `WG_003` Juego interior | 15 % | **19 %** | 7 % |
| Extremo | `WG_013` Desequilibrio en estático | 12 % | **16 %** | 10 % |
| Delantero | `ST_001` Dar salida, juego de espaldas | 10 % | **15 %** | 5 % |
| Delantero | `ST_003` Juego asociativo | 10 % | **3 %** | **17 %** |
| Delantero | `ST_007` Remate de cabeza | 7 % | **12 %** | 5 % |
| Lateral | 8 criterios movidos | — | — | — |

**Arquero, Mediocentro, 2 altura y 3 altura conservan pesos idénticos** a los del
2026-08-30 — verificado criterio por criterio.

Consecuencia: **la ponderación anterior queda sustituida entera**, no reinterpretada
como "el perfil genérico". En esos cuatro puestos ya no describe a nada. Las
lecturas que colgaban de ella —"el central del club es 44 % duelo"— se rehacen aquí.

#### Lo que cada perfil prioriza

| Perfil | Sus tres criterios de mayor peso |
|---|---|
| Arquero | Blocaje/desvío/despeje 25 % · Juego aéreo 20 % · Dominio del espacio 15 % |
| Central de área | **Duelo en la posición 23 %** · Juego aéreo 16 % · Defensa de área 15 % |
| Central de espacios | **Duelo fuera de la posición 27 %** · Vigilancias ofensivas 15 % · Juego aéreo 10 % |
| Lateral defensivo | Orientación como próximo 12 % · 1x1 defensivo 12 % · Orientación como alejado 10 % |
| Lateral ofensivo | Orientación como próximo 12 % · 1x1 defensivo 12 % · Orientación como alejado 10 % |
| Mediocentro | Dar continuidad hacia delante **25 %** · Equilibrio defensa-ataque 15 % · Salida en corto 15 % |
| 2 altura | Ubicación sin balón entre líneas **20 %** · Juego al espacio 15 % · Calidad técnica 12 % |
| 3 altura | Ubicación sin balón en MCB 15 % · Tiro exterior 12 % · Jugar en el sitio 10 % |
| Extremo de juego | **Juego interior 19 %** · Desequilibrio en estático 16 % · Presión tras pérdida 12 % |
| Extremo profundo | **Desequilibrio por velocidad 23 %** · Jugar en el sitio 10 % · Desequilibrio en estático 10 % |
| Delantero de posición | Calidad en la finalización **25 %** · Dar salida, juego de espaldas 15 % · Juego aéreo 12 % |
| Delantero de movilidad | Calidad en la finalización **25 %** · Juego asociativo 17 % · Juego al espacio 12 % |

Los pares se leen solos: el central **de área** defiende su zona y gana el duelo
en ella; el **de espacios** sale a cortar fuera de posición y vigila a los
alejados. El delantero **de posición** es referencia aérea y de espaldas; el **de
movilidad** asocia y ataca el espacio. El extremo **de juego** viene por dentro;
el **profundo** va por velocidad.

**Los dos laterales comparten sus tres criterios más pesados.** La diferencia
está más abajo: `FB_006` juego aéreo 10 → 4 %, `FB_004` defensa de área 10 → 4 %,
`FB_010` ABP defensivo 8 → 3 %, y al revés `FB_011` con recorrido 4 → 9 % y
`FB_012` calidad en los golpeos 3 → 6 %.

#### Un perfil no cambia el mapeo ni el grupo de comparación

Solo cambia cuánto pesa cada criterio. De ahí tres cosas, que no son opinión:

1. **El score 0-100 de cada criterio no depende del perfil.** Se calcula una vez
   por jugador, contra su grupo de comparación (puesto, liga, temporada,
   minutos). Los N perfiles son N medias ponderadas sobre ese mismo vector.
   **"Ordenar por perfil X" es gratis:** no reprocesa nada.
2. **El grupo de comparación sigue siendo el puesto, no el perfil.** Un central se
   compara con todos los centrales, no con "los centrales de área" — entre otras
   cosas porque nadie ha etiquetado a los jugadores por perfil, y etiquetarlos
   sería precisamente lo que el sistema tiene que evitar (§5.11).
3. **La fidelidad de cada criterio es la misma para todos los perfiles.** Lo que
   cambia entre perfiles es la **cobertura ponderada**, porque el mismo criterio
   sin dato pesa distinto en cada uno (§4.10).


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
  equipo ataca de derecha a izquierda): **1.517 eventos con norm = raw y 1.354
  con norm = espejo** (total 2.871). **Usar siempre las Norm** para cualquier
  métrica espacial.

  > **Corregido el 2026-09-27.** Este documento decía 1.520 / 1.351, que no se
  > pudo reproducir con ningún método de conteo. Lo verificado por el parser
  > (`tests/test_sics_json.py`): **la Norm es relativa al equipo del evento**, y
  > se espeja exactamente cuando ese equipo no es el que `attackingDirection`
  > marca como `leftToRight` en ese período. Son 1.517 eventos, sin una excepción.
- **Todo evento está espejado**: cada acción genera su gemela contraria
  (`Shot`/`Shot Against`, `Killer Pass`/`Killer Pass Against`, `Duel Won`/
  `Duel Lost`, `Set Pieces`/`Set Pieces Against`). **Riesgo de doble conteo**:
  filtrar siempre por equipo + tipo de evento propio.

  **Verificado el 2026-09-27: los eventos `… Against` llevan el equipo que
  DEFIENDE**, no el que ejecuta, y sus coordenadas Norm son las de ese equipo.
  `Shot Against` lleva además como jugador **al arquero que enfrenta el tiro**.
  Por eso el parser no los borra, solo los marca con `es_espejo`: para acciones
  propias se filtran fuera, pero sirven para las métricas del defensor.
  Hay seis: `Assist`, `Killer Pass`, `One-Two`, `Set Pieces`, `Shot`,
  `Side Balls` + ` Against`. `Duel Won`/`Duel Lost` **no** son espejo en ese
  sentido: cada uno es el evento propio de uno de los dos duelistas.
- **Dos claves que esta auditoría no había registrado** (2026-09-27):
  `result` (`POS`/`NEG`, 103 eventos: duelos y regates) e
  **`intersectionPoint` / `intersectionPointNorm`** (`x;y;z`, 74 eventos: solo
  `Shot`, `Shot Against`, `Goal`, `Goal Suffered`), el punto donde el tiro cruza
  la línea de gol **con su altura**. Es insumo directo para un xG propio (§5.20,
  opción C).
- **Los cambios y expulsiones sí están en el JSON**: `Player In` / `Player Out`
  (9 y 9) y `Red Card` (2), con minuto. Es lo que permite calcular minutos
  jugados sin depender del CSV.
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
- **Convenciones de tiempo y de anotación** (verificadas el 2026-10-04, base de
  `config/derivadas_sics.yaml`):
  - `t_fin_s` es el **final del clip de vídeo**, no de la acción: cada tipo de
    evento atómico tiene duración fija (`Pass` 8 s, `Duel` 12 s, `GK Play` 7 s).
    **El clip está centrado en la acción**: el instante real es
    `t_ini_s + (t_fin_s − t_ini_s) / 2`. Con esa corrección un `Pass` y su
    `Killer Pass` caen en el mismo segundo; con `t_ini_s` a secas, con 2 s de
    desfase. Resolución: 1 s.
  - **`Killer Pass`, `Side Balls`, `Assist` y `One-Two` anotan el mismo pase que
    un evento `Pass`** (62 de 62, 38 de 38, 22 de 22, 8 de 8). No son acciones
    aparte: contarlos junto a `Pass` es contar dos veces.
  - **`Pressure` es una fase de presión de un equipo** (16-75 s), con el equipo
    que presiona. No es una acción individual: por eso ninguna tiene jugador. Sí
    sirve para saber si un pase se dio bajo presión.
  - **`id_grupo` no es la posesión**: la mediana es un evento por grupo. La
    posesión hay que reconstruirla por orden y equipo.
  - Tras un `Possession Lost` viene un `Ball Recovery` del rival al segundo en
    120 de 122 casos.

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
- **El marcador de `Partido` puede llevar sufijo** (verificado el 2026-09-27):
  `1:1 (P)` en 2 filas y `4:1 (E)` en 1. Su significado no está documentado en lo
  que tenemos (¿penaltis, prórroga?); el parser lo guarda tal cual en
  `sufijo_marcador` sin interpretarlo.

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
criterios son los del catálogo vigente (§3.2), que no cambió con los perfiles.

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
pertenece cada una.** De las 41 asignaciones de Wyscout que solo tiene el club,
**40 la opción propia también las usa, colgadas de otro criterio**; solo
`Tarjetas rojas` desaparece. En SICS, 53 de 63 son reasignación y 10 quedan fuera.

**La diferencia sistemática está en los pares total/éxito.** De las 63 métricas
de Wyscout que solo tiene la propia, **41 son la mitad "lograda/ganada/precisa"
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

### 4.10 Cobertura ponderada — por perfil

La cobertura por datos **no se reparte pareja**, ni entre puestos ni entre los
perfiles de un mismo puesto. Con los pesos del club sobre la mesa (§3.4) esto deja
de ser una advertencia y pasa a ser un número: **cuánto del perfil que el club
dice querer se queda sin medir**.

**Por número de criterios** esto no se ve, porque el conteo es del puesto y no
distingue perfiles (fidelidad SICS, catálogo de 91):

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
criterio dado de baja, `WG_004`, era uno de los que sí tenían dato. Pero esta
tabla es la misma para los dos perfiles de extremo, y eso es justamente lo que
esconde el problema: contar criterios no ve que uno de los dos pone el 23 % de su
peso en el criterio de velocidad y el otro el 7 %.

**Por peso**, que es la lectura que importa, y **por perfil**, que es la unidad
correcta desde el 2026-09-20: dos perfiles del mismo puesto tienen cobertura
distinta porque el mismo criterio sin dato pesa distinto en cada uno.

Reparto del 100 % del peso de cada perfil entre criterios que la fuente mide,
aproxima o no mide. Ordenado por lo que SICS deja sin dato:

| Perfil | Wyscout mide / aprox / **sin dato** | SICS mide / aprox / **sin dato** |
|---|---|---|
| Delantero de posición | 16 % / 60 % / **24 %** | 64 % / 31 % / **5 %** |
| Delantero de movilidad | 19 % / 64 % / **17 %** | 64 % / 31 % / **5 %** |
| 2 altura | 15 % / 31 % / **54 %** | 20 % / 73 % / **7 %** |
| Arquero | 37 % / 47 % / **16 %** | 59 % / 32 % / **9 %** |
| Mediocentro | 54 % / 17 % / **29 %** | 52 % / 36 % / **12 %** |
| 3 altura | 32 % / 19 % / **49 %** | 44 % / 41 % / **15 %** |
| Central de área | 46 % / 26 % / **28 %** | 41 % / 42 % / **17 %** |
| Lateral defensivo | 27 % / 30 % / **43 %** | 39 % / 37 % / **24 %** |
| Central de espacios | 32 % / 36 % / **32 %** | 27 % / 46 % / **27 %** |
| Lateral ofensivo | 27 % / 29 % / **44 %** | 39 % / 34 % / **27 %** |
| Extremo de juego | 30 % / 14 % / **56 %** | 30 % / 38 % / **32 %** |
| **Extremo profundo** | 24 % / 9 % / **67 %** | 24 % / 21 % / **55 %** |

Y la misma tabla para el **ranking por defecto**, que es la media simple de los
perfiles del puesto (§5.19) — es la cobertura que ve quien no elige perfil:

| Puesto | Perfiles | Wyscout mide / aprox / **sin dato** | SICS mide / aprox / **sin dato** |
|---|---|---|---|
| Arquero | 1 | 37 % / 47 % / **16 %** | 59 % / 32 % / **9 %** |
| Central | 2 | 39 % / 31 % / **30 %** | 34 % / 44 % / **22 %** |
| Lateral | 2 | 27 % / 30 % / **44 %** | 39 % / 36 % / **26 %** |
| Mediocentro | 1 | 54 % / 17 % / **29 %** | 52 % / 36 % / **12 %** |
| 2 altura | 1 | 15 % / 31 % / **54 %** | 20 % / 73 % / **7 %** |
| 3 altura | 1 | 32 % / 19 % / **49 %** | 44 % / 41 % / **15 %** |
| **Extremo** | 2 | 27 % / 12 % / **62 %** | 27 % / 30 % / **44 %** |
| Delantero | 2 | 18 % / 62 % / **20 %** | 64 % / 31 % / **5 %** |

→ Todo esto se regenera con `analysis/gen_perfiles.py` →
**`analysis/Perfiles_y_cobertura.xlsx`**, que además trae los 12 vectores lado a
lado y el detalle del peso huérfano perfil por perfil.

Cuatro conclusiones:

1. **`Extremo profundo` es el perfil que no es evaluable con datos de eventos.**
   El **55 %** de su peso no lo mide ninguna fuente, y el pedazo más grande es
   `WG_014` **Desequilibrio por velocidad, al que el club le subió el peso de 15 %
   a 23 %** — el criterio más caro del perfil, y el que necesita tracking o GPS
   (§5.16), no otro proveedor de eventos.

   | Criterio sin dato | `Extremo de juego` | `Extremo profundo` |
   |---|---|---|
   | `WG_014` Desequilibrio por velocidad | 7 % | **23 %** |
   | `WG_010` Retornos | 10 % | 10 % |
   | `WG_008` Conectado en fase defensiva siendo alejado | 7 % | 7 % |
   | `WG_002` Jugar en el sitio | 3 % | 10 % |
   | `WG_001` Saber jugar por ambos perfiles | 5 % | 5 % |
   | **Total huérfano** | **32 %** | **55 %** |

2. **La distinción entre los dos extremos no sobrevive a los datos.** Medido: la
   distancia entre los dos vectores de peso es del **23 %** sobre el catálogo
   completo, pero baja al **16 %** si solo se miran los criterios con dato — y los
   dos mayores diferenciadores (`WG_014` 7→23 %, `WG_002` 3→10 %) son exactamente
   criterios sin dato. Es decir: **el club define "extremo profundo" por lo que
   ninguna fuente de eventos puede medir.** En los otros tres pares la distinción
   sí aguanta intacta:

   | Puesto | Distancia, catálogo completo | Distancia, solo lo medible | |
   |---|---|---|---|
   | Central | 35 % | 37 % | sí, intacta |
   | Delantero | 24 % | 25 % | sí, intacta |
   | Lateral | 17 % | 22 % | sí, y se acentúa |
   | **Extremo** | **23 %** | **16 %** | **no, se diluye** |

3. **Ponderada, la distancia entre proveedores es enorme, no marginal.** §4.9
   concluyó, contando criterios, que mezclar fuentes solo sumaba 2. Con los pesos
   delante, **Wyscout deja sin dato el 54 % del perfil de 2 altura que SICS cubre
   casi entero (7 %)**, el 49 % del de 3 altura (SICS 15 %) y el 67 % del de
   `Extremo profundo` (SICS 55 %). Lo que Wyscout aporta y SICS no son los
   despejes, que valen 2 % en central y 2 % en lateral. Contar criterios escondía
   el tamaño real de la diferencia, porque los criterios que solo SICS resuelve son
   justo los que el club pondera alto (`SH_004` 20 %, `TH_001` 15 %, `WG_003`
   19 %, `TH_005` 12 %).

4. **El 2 altura se sostiene sobre aproximaciones.** Solo el 20 % de su peso cae
   en criterios que SICS mide de verdad; el 73 % son aproximaciones. Su score va a
   ser el más frágil de los doce aunque su cobertura declarada sea del 93 %.

**La asimetría plantel / mercado sigue en pie:** los criterios sin dato son
"territorio del ojeador", y eso funciona para el plantel propio, que alguien ve
cada semana. Para un jugador en Panamá o Uruguay **no los resuelve nadie**.

Dos lecturas prácticas:

- **Comparar perfiles por su score no es comparar lo mismo.** El 0-100 ya es
  relativo a puesto y liga (§5.4), y además está construido sobre fracciones muy
  distintas del perfil: 95 % del delantero de posición, 45 % del extremo profundo.
- **El peso huérfano se reparte entre lo medible** (decidido el 2026-10-02,
  §4.13, §5.18). La cobertura de esta tabla se sigue mostrando como
  `peso_medible`, para que se vea sobre qué fracción del vector del club se
  construyó cada score.

### 4.11 Las hojas de métricas del Excel del club

Las tres hojas `2.Metricas_*` traen una lista de métricas por criterio para
Central, Mediocentro y Delantero. Lo que hay en la columna de métricas es la
propuesta que se les envió.

> **`SUPER DESTACADAS` queda descartada** (decisión del 2026-09-20). La columna
> está vacía en las tres hojas, la entrega del 2026-09-20 no las tocó, y **no se va
> a pedir**. Deja de ser una pregunta abierta y deja de ser un paso pendiente.
>
> **La priorización del club son los pesos, y solo los pesos.** Un criterio que
> pesa 25 % ya dice que ahí hay que mirar; marcar además qué métricas dentro de ese
> criterio son "las que importan" sería una segunda capa de priorización, sobre la
> misma cosa y en otro idioma. Con perfiles la redundancia es mayor todavía: el
> mismo criterio pesa 3 % en un perfil y 17 % en otro, y eso ya expresa el matiz
> que la columna pretendía capturar.
>
> Consecuencia práctica: **el modelo de cada proveedor usa todas las métricas que
> el mapeo le asigna a cada criterio** (§4.8, §4.14). Podar la lista, si alguna vez
> hace falta, sale de la revisión con el gerente deportivo —que mueve métricas de
> criterio o las saca de todos (§5.17)— y no de una columna del Excel.
>
> Las tres hojas siguen ocultas en el libro y rotuladas `DEFENSOR CENTRAL` y
> `DELANTERO` sin distinguir perfil. Ya no importa: no son un insumo pendiente,
> son el registro de lo que se propuso.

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
  del club, eso es el **55 % de `Extremo profundo`**, el 32 % de `Extremo de
  juego`, el 27 % de `Lateral ofensivo` y el 27 % de `Central de espacios`
  (§4.10). Es el proveedor con más potencial de mover la aguja, y el único que
  puede: de ese 55 % recupera 50 (§4.13).
- **Opta** es otro proveedor de eventos: entra como un modelo más, con su propio
  mapeo. No resuelve los criterios sin dato, pero sí es una tercera lectura
  independiente para calibrar (§5.3).

Ninguno de los dos está contratado. Lo que sí queda fijado es que **el diseño no
puede asumir dos proveedores** (§5.1, §5.8).

### 4.13 El peso huérfano: qué pasa si nadie decide

> **Decidido el 2026-10-02: opción A, renormalizar.** Lo que un proveedor no mide
> se sabe de antemano —está en su mapeo— y no depende del jugador. Por eso esos
> criterios salen del vector y su peso se reparte **en proporción** entre los que
> sí se miden, por perfil y por proveedor. Se acepta conscientemente que eso
> desfavorezca o desdibuje algunos perfiles, empezando por `Extremo profundo`.
> El análisis de abajo se conserva como registro de lo que implica (§5.18).

Es la pregunta abierta más importante que hay hoy, y la única que **se resuelve
sola en la peor dirección si no se plantea**. Esta sección es el material para
llevársela al club (§7.1, punto 1). **Con perfiles se agrava**, porque el club
concentró más peso justo donde no hay dato.

**El problema.** El club ponderó los 91 criterios sin tener delante cuáles se
pueden medir. En consecuencia hay peso asignado a criterios que ninguna fuente de
eventos mide. En `Extremo profundo` son **55 puntos de 100**:

| Criterio del extremo sin dato | `Extremo de juego` | `Extremo profundo` |
|---|---|---|
| `WG_014` Desequilibrio por velocidad | 7 % | **23 %** |
| `WG_010` Retornos | 10 % | 10 % |
| `WG_008` Conectado en fase defensiva siendo alejado | 7 % | 7 % |
| `WG_002` Jugar en el sitio | 3 % | 10 % |
| `WG_001` Saber jugar por ambos perfiles | 5 % | 5 % |
| **Total huérfano** | **32 %** | **55 %** |

#### Opción A · renormalizar

Repartir ese peso entre lo que sí se mide, en proporción. **Es lo que ocurre por
defecto si nadie decide nada**: se divide cada peso por la cobertura y el
resultado vuelve a sumar 100 %. Nadie elige el reparto, pero el reparto existe.

En `Extremo profundo`, donde se divide por 0,45:

| Criterio con dato | Puso el club | Acaba pesando |
|---|---|---|
| `WG_013` Desequilibrio en estático | 10 % | **22 %** |
| `WG_006` Calidad técnica, centro y tiro | 10 % | **22 %** |
| `WG_003` Juego interior | 7 % | 16 % |
| `WG_009` Presión tras pérdida | 7 % | 16 % |
| `WG_011` Duelo defensivo | 4 % | 9 % |
| `WG_007` Llegada desde lado contrario | 5 % | 11 % |
| `WG_012` Continuidad en el juego | 2 % | 4 % |

Tres efectos, los tres indeseables:

- **El criterio que define el perfil desaparece.** El club dijo que un extremo
  profundo es, ante todo, velocidad: 23 %, el peso individual más alto que ha
  asignado a nada en ese puesto. Renormalizando, vale 0.
- **Manda el criterio que quedó segundo por descarte.** "Desequilibrio en
  estático" pasa de 10 % a 22 %: más del doble, sin que nadie lo haya pedido.
- **Los dos perfiles de extremo se vuelven casi el mismo ranking.** Esto está
  medido, no supuesto: la distancia entre sus vectores cae del 23 % al 16 % al
  quitar lo que no se mide (§4.10). Ofrecer "Ordenar por extremo profundo" y
  devolver casi la lista del extremo de juego es peor que no ofrecerlo.

En una frase: **el ranking deja de ordenar por el perfil que el club pidió y pasa
a ordenar por el perfil que los datos permiten**, sin avisar en ninguna parte.

#### Opción B · dejarlo caer

El score se calcula sobre 45 puntos en vez de 100, y el informe declara
"cobertura 45 %". Los pesos se respetan tal como los escribió el club.

Es honesto y es incómodo: un extremo profundo y un delantero de posición (95 % de
cobertura) no son comparables mirando el número solo, y hay que explicar cada vez
qué significa un 41 sobre 45.

#### Cuánto cambia en cada perfil

Fidelidad SICS. La última columna es el criterio más pesado del perfil y cuánto
crecería al renormalizar — sirve para ver dónde la decisión es de trámite y dónde
no.

| Perfil | Cobertura | Huérfano | Criterio que más gana |
|---|---|---|---|
| Delantero de posición | 95 % | 5 % | Calidad en la finalización 25 % → 26 % |
| Delantero de movilidad | 95 % | 5 % | Calidad en la finalización 25 % → 26 % |
| 2 altura | 93 % | 7 % | Ubicación sin balón entre líneas 20 % → 22 % |
| Arquero | 91 % | 9 % | Blocaje, desvío, despeje 25 % → 27 % |
| Mediocentro | 88 % | 12 % | Dar continuidad hacia delante 25 % → 28 % |
| 3 altura | 85 % | 15 % | Ubicación sin balón en MCB 15 % → 18 % |
| Central de área | 83 % | 17 % | Duelo en la posición 23 % → 28 % |
| Lateral defensivo | 76 % | 24 % | Orientación como próximo 12 % → 16 % |
| Central de espacios | 73 % | 27 % | Duelo fuera de la posición 27 % → **37 %** |
| Lateral ofensivo | 73 % | 27 % | Orientación como próximo 12 % → 16 % |
| Extremo de juego | 68 % | 32 % | Juego interior 19 % → **28 %** |
| **Extremo profundo** | **45 %** | **55 %** | Desequilibrio en estático 10 % → **22 %** |

**En los seis primeros se puede renormalizar sin discusión**: el desplazamiento es
de uno a tres puntos. **En los centrales, los laterales y sobre todo los extremos
no**: ahí la renormalización reescribe el perfil que el club acaba de definir.

#### Dónde importa, y dónde no

Para el **plantel propio** esto casi no pesa: los criterios sin dato los cubre el
ojeador, que ve al jugador cada semana. **El problema es la búsqueda de mercado**,
donde de un extremo en Panamá o Uruguay nadie va a resolver ese 55 % (§4.10).

#### Qué se le pregunta al club

No "A o B", sino cuatro preguntas concretas y en este orden:

1. **¿Renormalizar o reportar sobre la cobertura?** Con la tabla de arriba
   delante, para que vean adónde va su 55 %.
2. **¿`Extremo profundo` se ofrece como perfil?** Es la pregunta nueva que traen
   los perfiles, y es incómoda: **es un perfil definido por lo que no se puede
   medir**. Con datos de eventos, ordenar por él devuelve casi la misma lista que
   `Extremo de juego`. Hay tres salidas: ofrecerlo declarando 45 % de cobertura,
   no ofrecerlo hasta que haya tracking, o repesarlo.
3. **¿Quieren repesar los extremos, los laterales y los centrales sabiendo esto?**
   Es la salida más limpia: rehacer esos pesos con el mapa de cobertura al lado.
   Sigue siendo su criterio, pero informado.
4. **¿Se contrata SkillCorner?** De ese 55 % de `Extremo profundo`, el tracking
   recupera **50 %** — `WG_014` velocidad, `WG_010` retornos, `WG_008` conexión sin
   balón y `WG_002` jugar en el sitio. Solo quedaría fuera `WG_001` "ambos
   perfiles" (5 %), que no es tracking sino saber con qué pie se ejecuta cada
   acción. **Es la única opción que vuelve innecesarias las anteriores** (§4.12).

> ~~**Mientras no haya respuesta**, la regla provisional es la opción B~~.
> **Sustituido el 2026-10-02 por la opción A** (ver la nota al inicio de esta
> sección y §5.18). Las preguntas 2 a 4 siguen en pie.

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
las 72 columnas de Wyscout solo quedan **4** sin asignar (`Tarjeta amarilla` y
`Tarjeta roja`, que son el **minuto** de la tarjeta, no un conteo; `Tarjetas rojas`;
y `Pases hacia atrás logrados`), y de las 142 de SICS quedan 29 — casi
todas de penaltis, tiros libres directos y goles por tipo de origen, que ningún
criterio del club menciona.

---

## 5. Decisiones de diseño

1. **Un modelo completo por proveedor** (decisión del 2026-08-30). No se elige un
   proveedor ni se reparten capas entre ellos: **cada proveedor tiene su propio
   sistema de punta a punta** —su mapeo criterio → métricas, sus grupos de
   comparación, sus scores— y todos hablan el mismo idioma de `criterio_id`, de
   pesos y de **perfiles** (§5.19): los perfiles son del club, no del proveedor, y
   los 12 valen igual para los cuatro. El informe dice con qué modelo se generó.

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
   produce un score **0-100 dentro de puesto y liga**; el score de un **perfil** es
   la media ponderada de esos criterios con el vector de ese perfil (§5.19). El
   score por criterio **no depende del perfil**: se calcula una vez y lo reutilizan
   los N. Qué significa esa frase, en concreto:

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
   ojeador. Se reporta **por perfil y por proveedor** —no por puesto, porque dos
   perfiles del mismo puesto tienen cobertura distinta— y **en peso, no en número
   de criterios**: con los pesos del club, la cobertura de SICS va del 95 % en
   `Delantero de posición` al **45 % en `Extremo profundo`** (§4.10), y la de
   Wyscout baja hasta el 33 % en ese mismo perfil. Contar criterios subestima el
   problema por partida doble: los que faltan no son los que el club pondera bajo,
   y el conteo por puesto no ve que un perfil ponga el 23 % donde el otro pone
   el 7 %.
7. **Todo lo configurable es configuración, no código.** **Los perfiles y sus
   pesos** (§5.19), **el mapeo criterio → métricas de cada proveedor**, factores
   por liga y por equipo, umbrales y filtros viven en archivos de configuración
   versionados. El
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
10. **Arquetipos emergentes, además de los perfiles del club.** Dos cosas
    distintas que conviene no confundir, sobre todo desde que existen los perfiles
    (§5.19):

    - **Perfil del club** = un vector de pesos que el club escribió, con nombre
      propio (`Central de espacios`). Dice **qué se premia**. Es normativo y viene
      de fuera.
    - **Arquetipo emergente** = un grupo que sale de los datos por clustering
      sobre el vector de criterios de los jugadores. Dice **qué hay ahí fuera**.
      Es descriptivo y no lo decide nadie.

    Los arquetipos siguen sin declararse de antemano: no se impone un catálogo de
    subroles. Dos centrales pueden ser buenos de formas opuestas y eso será visible
    en su vector de criterios. Se entregan arquetipos por clustering y búsqueda por
    similaridad a un jugador de referencia, con el perfil descrito por sus criterios
    marcados, no por una etiqueta impuesta.

    Que el club haya nombrado perfiles **no los convierte en etiquetas de
    jugador**: nadie clasifica a un jugador como "central de espacios". El perfil
    ordena el ranking; el arquetipo describe al jugador. Cruzarlos —ver si los
    mejores por `Central de espacios` caen todos en el mismo clúster— es una buena
    validación de que los pesos del club describen algo real.
11. **Un solo puesto por lado: lateral y extremo no se separan en derecho e
    izquierdo**, igual que en el material del club. El pie dominante es un filtro
    (§5.9), no un puesto distinto. Ojo con el nombre: esto va de **lado**, no de
    los perfiles del club, que sí subdividen cuatro puestos (§5.19).
12. **Todo ranking con incertidumbre.** Muestras chicas ⇒ shrinkage hacia la
    media de liga y puesto; umbral mínimo de minutos para ser evaluable.
13. **Entrega: dashboard en Streamlit, local** (decisión del 2026-09-27). Sustituye
    al PDF, que deja de ser el entregable. El dashboard presenta los rankings y
    **se alimenta de la capa de scoring**: la app no recalcula nada por su cuenta,
    solo lee los scores ya calculados y aplica los filtros a demanda (§5.9). El
    selector de perfil (§5.19), el proveedor (§5.2) y la cobertura ponderada
    (§5.18) son parte de la vista, no opciones escondidas.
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

    ~~**Sí tienen un lugar, como filtro negativo (§5.9), nunca como puntaje.**~~
    **Descartado el 2026-10-04 (decisión del autor): no se usan tampoco como
    filtro negativo.** Una alerta junto al jugador se lee como un castigo aunque
    no toque el score, y solo podía falsar, nunca confirmar. Los criterios sin
    dato se quedan en eso: sin dato, del ojeador.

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
    pudo medirse — **por perfil, que es donde el número cambia** (§4.10). Ni se
    inventa un proxy, ni se esconde: se muestra.

    **El peso huérfano se renormaliza** (decisión del 2026-10-02, sustituye a la
    regla provisional de no renormalizar). Qué criterios no mide cada proveedor
    se sabe desde el inicio —`fidelidad: no mide` en su `mapeo_<proveedor>.yaml`—,
    así que:

    - esos criterios **salen del vector** de cada perfil, para ese proveedor;
    - su peso se **reparte en proporción** entre los criterios medibles: el
      vector ajustado vuelve a sumar 1 y conserva las razones que puso el club;
    - **se acepta que eso desfavorezca a algunos puestos o perfiles.** En
      `Extremo profundo` (SICS) solo es medible el 45 % del vector, y velocidad
      (23 %) pasa a valer 0; el ranking se parece mucho al de `Extremo de juego`
      (§4.13).

    Lo que **no** cambia: dentro de un criterio solo existen los indicadores con
    métrica (§5.21), y un dato que falta **en un jugador concreto** —nulo en un
    partido, criterio medible aún sin indicadores— no se renormaliza: baja la
    `cobertura` de ese jugador, que va de 0 a 1 sobre lo medible.

    **Matiz del 2026-10-25: el hueco de todo el grupo se reparte también.** Un
    criterio sin dato en **ningún** jugador de su grupo (liga × temporada × puesto)
    —la liga no trae la columna, o no hay JSON de esa liga— es, como lo no medible,
    un hueco que se conoce antes de mirar a nadie: sale del vector de ese grupo y su
    peso se reparte en proporción. Antes contaba 0 para todos, y con los 15 criterios
    de la tanda 2 sin JSON los puntos de SICS se hundían: la media de los laterales
    era 27,5 (= 50 × 0,55) y nadie pasaba de 38, así que "50 = el promedio" dejaba de
    valer y la comparación con Wyscout y entre puestos engañaba. Y al llegar los
    primeros JSON, los pocos con derivadas habrían subido de golpe sobre su propio
    grupo. El hueco de **un** jugador sigue contando 0. Nueva columna `peso_grupo`:
    parte del vector del proveedor con dato en el grupo. El dashboard lista esos
    criterios en el ranking.

    **Matiz del 2026-10-31: en Wyscout el hueco de grupo se resuelve por
    indicador, no por criterio.** Si una **columna** falta en toda la liga (las 16
    que el export de liga no trae), salen solo los indicadores que la usan y el
    criterio se calcula con los demás, que pesan igual entre sí (`CB_004` pasa de 6
    indicadores a 4). El criterio solo queda sin dato si se le caen todos: hoy, los
    dos de despejes orientados (`CB_006`, `FB_008`). Con la regla anterior se caían
    32 de 55 criterios y al central le quedaba el 2 % del perfil; ahora, el 70 %.
    Se activa con `hueco_de_grupo: quitar_indicador` en
    `config/indicadores_wyscout.yaml`. **SICS sigue con la regla anterior**: sus 15
    criterios de zona y secuencia se definen por las derivadas del JSON, y medirlos
    sin ellas repetiría otros criterios del puesto (§7.2 punto 14). A cambio,
    algunos criterios de Wyscout se miden con menos señal: `DM_002` queda con 1 de 4
    indicadores, `CB_001`, `CB_004`, `FB_001` y `FB_004` quedan con los mismos 4, y
    los de continuidad pierden los balones perdidos (§5.17, a revisar).

    En la salida del motor, por perfil: `puntos` (0-100 sobre el vector
    ajustado), `cobertura` (parte del vector ajustado con dato en ese jugador) y
    `peso_medible` (parte del vector original del club que el proveedor puede
    medir, la tabla de §4.10). La cobertura ponderada sigue a la vista; lo que
    cambia es que ya no recorta el score.
19. **Un puesto tiene N perfiles; el ranking por defecto es su media simple**
    (decisión del 2026-09-20). Un perfil es un vector de pesos sobre los mismos
    criterios del puesto (§3.4). Hay 12 sobre 8 puestos, y los cuatro puestos con
    un solo perfil son definitivos, no un pendiente.

    - **Por defecto**, el ranking de un puesto usa la **media simple** de los
      vectores de sus perfiles. Equiponderada: el club no ha dicho que un perfil
      importe más que otro, y suponerlo sería inventar.
    - **`Ordenar por perfil X`** recalcula el ranking con el vector de X. Es una
      opción de consulta, no un modelo distinto.

    Dos cosas que esto NO cambia, y conviene tenerlas claras antes de escribir
    código:

    > **El score por criterio no depende del perfil.** Se calcula una vez por
    > jugador contra su grupo de comparación; los N perfiles son N medias
    > ponderadas sobre ese mismo vector. Cambiar de perfil no reprocesa nada.
    >
    > **El grupo de comparación sigue siendo el puesto.** Un central se compara
    > con todos los centrales, no con "los centrales de área": nadie ha etiquetado
    > a los jugadores por perfil, y etiquetarlos a mano sería justo lo que §5.11
    > evita. El perfil dice qué se premia, no contra quién se mide.

    Con la renormalización (§5.18) el vector por defecto es la **media de los
    vectores ya ajustados** de los perfiles —no la media original ajustada—. Así
    sigue valiendo que promediar los N scores de perfil y puntuar con el vector
    por defecto dan el mismo número, y cada perfil sigue pesando igual. Se
    implementa como un vector más (`vectores_puesto` en
    `src/uc_scout/scoring/motor.py`), no como un post-proceso.

    Lo que obliga: **todo score lleva `perfil` en su clave**, junto a `proveedor` y
    `version_config` (§8 Convenciones). Un ranking por defecto y uno por perfil son
    dos resultados distintos, y el informe dice cuál es. Y los perfiles viven en
    `config/perfiles.yaml`: añadir uno, repesarlo o darlo de baja es editar ese
    archivo (§5.7), nunca tocar el pipeline.
20. **Componente de IA del TFM: opción B, con los contenidos del máster**
    (opciones documentadas el 2026-09-27; **decidido el 2026-11-15**). El proyecto es
    un TFM de IA aplicada al deporte (§1), así que lleva un componente de machine
    learning o redes neuronales como núcleo.

    > **Decisión del autor (2026-11-15):** la parte de IA se hace con los
    > contenidos de los módulos del máster —**4, machine learning con
    > scikit-learn; 5, deep learning con TensorFlow/Keras**; y opcionalmente **6,
    > NLP** para informes en texto—. Es la opción B (similaridad), medida en
    > experimentos. Resultado y diseño al final de este punto y en §7.2 punto 25.

    **Restricción que ordena todo: un modelo supervisado necesita etiquetas que
    existan de verdad en los datos.** Verificado en el JSON de muestra, las que hay:

    - resultado de la acción: `Shot` → `Goal`, tag `Accurate` en pases,
      `Possession Lost`;
    - secuencias de juego enlazadas por `idGroup`, con coordenadas `*PointNorm` y
      minuto (§4.1);
    - puesto en la alineación (`position`, `module_position` en `matchData`).

    **Descartado por el propio diseño**, no por gusto:

    | Idea | Por qué no |
    |---|---|
    | Predecir la valoración 1-2-3 del ojeador | Esos datos nunca van a estar disponibles (§5.5) y el sistema no emula al ojeador (§3.2) |
    | Traducir scores Wyscout ↔ SICS con un modelo | §5.3 prohíbe convertir un score de un proveedor al otro; §5.2, no se fusionan |
    | Predecir los criterios sin dato (velocidad, retornos, jugar en el sitio…) | No hay etiqueta y el evento no existe: el comportamiento correcto no genera evento, hace falta tracking (§5.16) |
    | Atribuir las presiones a un jugador | Las 31 `Pressure` de la muestra no tienen jugador en ningún caso (§4.1): no hay nada con qué aprender |

    **Las cuatro opciones que sí caben:**

    | | Qué es | Etiqueta / validación | Cómo entra al sistema | Pega |
    |---|---|---|---|---|
    | **A** | Red neuronal de **valor de la acción** (tipo VAEP) sobre el eventing SICS: probabilidad de gol a favor / en contra en las N acciones siguientes | Supervisada; la etiqueta sale del propio JSON | Nueva métrica en `mapeo_sics.yaml` (§5.17), para criterios como `ST_008`, `TH_008`, `DM_003`. Sustituye la dependencia del CSV para xG/xT (§4.2). Un solo proveedor (§5.2) | Volumen: la muestra tiene 34 tiros y 3 goles en un partido. Necesita muchos partidos y el cupo es ~45 JSON/semana (§4.2) |
    | **B** | **Embeddings de jugador** (p. ej. autoencoder) → **arquetipos por clustering y búsqueda por similaridad** a un jugador de referencia | No supervisada. Validación prevista en §5.10: cruzar clústeres con los rankings por perfil. Y con los jugadores de referencia y anti-referencias por perfil (§6), cuando lleguen | Ya está en el diseño (§5.10): el dashboard ofrece "jugadores parecidos a X", **dentro de un mismo proveedor** (§5.2) | Validar sin etiquetas es más blando; los jugadores de referencia llevan pendientes desde el 2026-08-18 |
    | **C** | **xG propio** desde el JSON | Supervisada (`Shot` → `Goal`) | Métrica de `ST_006` y de los criterios de remate | Es A reducido: más validable, menos ambicioso. Mismo problema de volumen |
    | **D** | **Clasificador de puesto** a partir de las acciones del jugador | Supervisada, con el puesto de la alineación | Resuelve cómo asignar cada jugador a uno de los 8 puestos del club, que el documento no define | Poco para ser el núcleo de un TFM; sirve como pieza auxiliar. **Resuelta sin ML el 2026-10-04** (§7.2 punto 18): sistema + casilla del JSON da el puesto exacto, 12 de 12 contra el CSV |

    **Lo común a las cuatro: dependen del volumen de partidos.** Con un partido no
    se entrena ni se valida nada. Por eso descargar partidos (§7.2, punto 9) pasa
    de urgente a imprescindible, y el parser del JSON (§7.2, punto 10) es el
    primer paso elija la opción que se elija.

    Pendiente de comprobar antes de elegir framework: disponibilidad de PyTorch
    para Python 3.14, que es la versión instalada. **Resuelto:** el entorno de uv
    usa Python 3.12, donde PyTorch está disponible.

    **Línea base de la opción B, hecha el 2026-10-04** (`src/uc_scout/ml/`, §7.2
    punto 17). Es el punto de comparación del modelo neuronal: cualquier embedding
    (autoencoder) tiene que superar estas mismas métricas de validación.

    **Resultado, 2026-11-15** (§7.2 punto 25). El framework es **Keras 3 sobre
    TensorFlow** (el del módulo 5), en el grupo opcional `ml` de `pyproject.toml`;
    el dashboard no lo necesita.

    - **La señal autosupervisada**: SICS entrega un CSV por torneo, así que el mismo
      jugador aparece en Apertura y Clausura de la misma liga. "Estas dos filas son
      el mismo jugador" es una etiqueta real, sin pedírsela al club. Sirve para
      **validar** la similaridad (¿la fila de un torneo encuentra la del otro?) y para
      **entrenarla**.
    - **Indicadores, no criterios**: 5-10 criterios por puesto son pocos números para
      distinguir a un jugador; los 10-38 indicadores recuperan cerca del doble.
    - **Autoencoder vs PCA**: al reconstruir, el PCA va igual o por delante (SICS
      < 1 punto en cinco de siete puestos; Wyscout 1-3); el autoencoder con máscara gana
      al **deducir indicadores ocultos** en 11 de 15 puestos × proveedor (los 8 de
      Wyscout), a veces por mucho (Wyscout Arquero R² 0,25 contra −0,16). Era 13 de 15
      con los datos de noviembre. Es la ventaja real del deep
      learning aquí (módulo 5, tema 4: datos dispersos y ruidosos). No se usa para
      inventar scores (§5.18).
    - **Similaridad**: la métrica **lineal** aprendida de los pares (blanqueo) mejora
      el top-1 sobre el coseno crudo en cuatro de siete puestos (Mediocentro +4,
      Extremo +2) y pierde en Lateral y Arquero; la **red contrastiva** (tres
      versiones, la última residual sobre la lineal) queda **igual o ≈ 1 punto por
      encima** de la lineal en seis de siete, dentro del ruido entre semillas. La
      estructura que identifica a un jugador es sobre todo lineal; con ~4.300 pares
      (antes ~3.100) la red empieza a separarse un poco. Es el resultado del TFM para
      el módulo 5, tema 5 (ML vs DL), y es honesto. Corrida del 2026-12-05.
    - **Arquetipos**: no hay grupos claros (silueta 0,21-0,27, apenas sobre la nula):
      los jugadores forman un continuo.
    - **En el dashboard (desde el 2026-12-05): parecidos según el club.** "Parecidos"
      compara por indicadores **ponderados por el perfil elegido**: cada estadística pesa
      lo que pesa su criterio en ese perfil, repartido entre los indicadores del criterio
      (como el score). Pensado para "se va un jugador: dame 10 parecidos en lo que el
      club valora". Sin selector indicadores / criterios. La métrica aprendida con pesos
      es **diagonal** (1 / variación de cada estadística entre torneos del mismo
      jugador): la completa (blanqueo) es invariante a reescalar columnas y **borraba los
      pesos del club** (mismo top-1 con y sin pesos, verificado). La diagonal mejora al
      ponderado sin métrica en 10 de 12 puestos × proveedor (1-5 puntos).
      Texto anterior: "Parecidos" compara por indicadores y usa la métrica
      aprendida **solo si mejora en validación cruzada sobre ese puesto**, decidido
      con los datos de cada corrida. Con los datos del 2026-12-04: SICS en 4 de 7
      puestos (Central, Mediocentro, Extremo, Delantero), Wyscout en 3 de 8 (Arquero,
      Lateral, Extremo), por 1-4 puntos.
21. **Del dato crudo al score del criterio** (2026-09-27). Orden de la cadena:
    **temporada → shrinkage → escala común → criterio → perfil.**

    **Decidido por el autor:**

    - **Agregación por temporada como suma de sumas.** Un porcentaje de temporada
      es `Σ logrados / Σ intentos` sobre todos sus partidos, no la media de los
      porcentajes de cada partido. Los conteos se expresan por 90 con los minutos
      totales (§8).
    - **Dentro de un criterio, todos sus indicadores pesan igual**: con 4, un 25 %
      cada uno. Coherente con §4.11: la única priorización del club son los pesos
      por criterio.
    - **Shrinkage por bayes empírico** (§5.12). Los porcentajes se encogen con un
      **Beta-Binomial**: al registro real del jugador se le suman intentos
      "virtuales" con la tasa media de su grupo (puesto × liga × temporada). Con
      pocos intentos domina la media; con muchos, su dato. La fuerza del prior
      **se estima de los datos del grupo**, no se elige a mano. Para los conteos
      por 90 el análogo es **Gamma-Poisson**, con los minutos como exposición.
    - **Tabla maestra de jugadores** (§4.6, §7.2 punto 13): enlace SICS ↔ Wyscout
      por **mismo partido (fecha + rival) + mismo equipo + apellido sin tildes +
      inicial**, con un archivo de correcciones manuales en `config/`.

    - **Escala común = percentil dentro del grupo de comparación** (§5.4),
      confirmado el 2026-09-27. Hace falta porque los indicadores tienen unidades
      distintas (%, por 90, xG) y hay que sumarlos: primero dentro del criterio,
      después entre criterios con los pesos del perfil. Los indicadores donde
      "menos es mejor" (pérdidas, regates sufridos) se invierten.
    - **Cada par total/éxito da dos indicadores: volumen por 90 y % de éxito**,
      confirmado el 2026-09-27. Así el porcentaje no esconde el volumen. Por eso el
      "indicador" no es la columna cruda: `Pases` y `Pases logrados` juntas no son
      dos indicadores de volumen.
    - **Puesto por partido desde el código de posición del proveedor, y puesto de
      temporada = el de más minutos** → `config/puestos.yaml`. La tabla la valida
      el club: Mediocentro, 2 altura, 3 altura y los carrileros no tienen una
      traducción obvia, y van marcados `a_validar`.

    **Supuesto de trabajo: sin límite de descarga** (decisión del 2026-09-27). Se
    diseña como si se pudiera descargar todo lo necesario: ligas enteras para los
    grupos de comparación y, en SICS, el JSON **y** el CSV de cada partido. El
    tope de ~45 JSON por semana y la duda del export masivo de Wyscout (§6) no
    condicionan el diseño; si luego aprietan, se resuelve entonces.


---

## 6. Preguntas abiertas

**Las tres primeras son las que bloquean.**

- [x] ~~ **¿Se ofrece `Extremo profundo` como perfil?**~~ *(cerrada el 2026-11-01, ver tabla de resueltas)* Pregunta nueva, y la más
      incómoda que traen los perfiles: **está definido por lo que no se puede
      medir**. Con datos de eventos, ordenar por él devuelve casi la misma lista
      que `Extremo de juego` — medido, no supuesto (§4.10, §4.13).
- [x] ~~ **¿Se contrata SkillCorner?**~~ *(cerrada el 2026-11-01, ver tabla de resueltas)* Es la única vía para los criterios que el
      eventing no puede medir (§4.12), y el club **acaba de subirles el peso**.
      Mientras no se decida, los dos extremos y los dos laterales se evalúan cojos
      y hay que decirlo en el informe.
- [x] ~~ **Jugadores de referencia y anti-referencias**~~ *(cerrada el 2026-11-01, ver tabla de resueltas)* por puesto, para validar que
      el ranking los recupera. Pedido desde el 2026-08-18, sin respuesta. **Con
      perfiles conviene pedirlos por perfil**: un central de área de referencia no
      es el mismo jugador que uno de espacios, y es la única forma de comprobar
      que los dos vectores ordenan distinto sobre jugadores reales.

Del proveedor y sus límites:

- [x] ~~ **Confirmar por escrito el alcance de la licencia**~~ *(cerrada el 2026-11-01, ver tabla de resueltas)* de SICS y de Wyscout. La
      respuesta de §4.12 es sobre cobertura, y cubrir no es tener licenciado.
- [x] ¿Existe **export masivo por liga** en Wyscout, o solo jugador por jugador?
      **Sí** (2026-10-25): la búsqueda avanzada exporta la liga entera, una fila por
      jugador (§2, §7.2 punto 23). Queda pedir que la plantilla traiga todas las
      columnas que usamos.
- [x] ~~¿Algún export o la API de Wyscout trae el **desglose de tiros por zona** y
      el **remate de cabeza**? Seis criterios dependen de eso (§4.8), y con pesos
      son 10 % del mediocentro, 20 % del 2 altura, 19 % del 3 altura y **12 % del
      `Delantero de posición`**, donde el club subió el remate de cabeza de 7 % a
      12 %.~~ **No** (autor, 2026-11-24): esos seis criterios siguen sin dato en Wyscout.
- [x] ~~¿**API** en SICS, Wyscout, SkillCorner u Opta?~~ **No hay** (autor,
      2026-11-24): todo sigue por archivo (§5.8).
- [x] ~~ Confirmar con SICS por qué el CSV de J24 trae 12 de 16 jugadores.~~ *(cerrada el 2026-11-01, ver tabla de resueltas)*
      **Descartado que sea un filtro por minutos** (2026-09-27): falta Martínez,
      titular con 75,4 min, y están Cacciabue (50,8) y Mina (75,7). **Y el CSV de
      temporada tampoco lo trae** (2026-10-12): 1.114 min en Wyscout, ausente en SICS.
- [x] ~~ **¿Por qué SICS no rellena `Goals Provoked` en 17 de las 27 ligas**~~ *(cerrada el 2026-11-01, ver tabla de resueltas)* (Serie A,
      Argentina, Colombia, Perú…) y sí en Serie B, Uruguay Apertura o Brasil C? Sin
      ella, `ST_008` queda sin dato para todos los delanteros de esas ligas.
      Relacionado: **Bolivia Clausura** llega con medio export vacío (§7.2 punto 22). Si no se arregla en origen, decidir con el gerente si sale del
      criterio (§5.17).
- [x] **El 2 altura no existe en SICS**: su posición detallada no distingue
      interior de pivote (`Defensive Midfielder`). **Se acepta** (decisión del autor,
      2026-11-24): en SICS todos van a Mediocentro y el 2 altura se evalúa solo con
      Wyscout. La vía del JSON quedó cerrada al no esperarse los JSON (§6, resueltas
      2026-11-01); no se toma la posición de Wyscout ni se separa con un modelo.
- [ ] **¿Se integran los exports de liga entera de Wyscout** (`Descargas_UC`, §2)?
      Son el grupo de comparación que a Wyscout le falta (Ecuador A 2026: 408
      jugadores, contra 16 planteles bajados uno a uno), pero son **otro formato**
      —/90 y % de temporada, no partido a partido—, con columnas que el export por
      jugador no trae (`Aceleraciones`, `Desmarques`, `Pases progresivos`, `Third
      assists`), y **las de 2026 se cortaron a fin de mayo**. Hace falta su propio
      mapeo e indicadores y volver a bajarlas al día. Por el §5.2, serían un tercer
      modelo o sustituirían al por jugador, nunca mezclados.
      **Avance 2026-10-25:** adoptado que sustituyen al export por jugador en su liga ×
      temporada, y el parser está hecho y verificado (§7.2 punto 23). **Pendiente de
      Stalin**: re-exportar al día y añadir las columnas que faltan (mensaje enviado vía
      Diego). Y confirma de paso la pregunta de más arriba: **sí hay export masivo por
      liga en Wyscout**.
      **Resuelto el 2026-10-31 (decisión del autor):** se integran los de Diego
      (`TorneoXTorneo`) para las siete ligas del alcance, tal como vienen —12 meses, sin las 16
      columnas— (§2, §7.2 punto 24). Queda abierto si Diego puede re-exportar por
      temporada 2026, con las columnas y con un mínimo de minutos más bajo.
- [x] ~~ **¿Qué papel tiene EA FC?**~~ *(cerrada el 2026-11-01, ver tabla de resueltas)* Son ratings de videojuego (ritmo, aceleración,
      sprint…), no eventos. Tentador para `WG_014` / `FB_016` (velocidad), pero eso
      es exactamente "rellenar un hueco con otra cosa" (§4.14, §5.16): una nota de EA
      no es dato duro. Usos que no chocan con §5: contexto en la ficha, o validación
      externa del componente de ML. FM no llegó.
- [x] ~~ **Las listas del club en `Descargas_UC`**~~ *(cerrada el 2026-11-01, ver tabla de resueltas)* (`2da Altura`, `Jugadores Ofrecidos`,
      `Lista 2025`) ¿son jugadores de referencia (§6, arriba)? `2da Altura` tiene 4
      nombres: es lo más parecido a una referencia por perfil que ha llegado.
- [ ] Faltan **México**, **Brasil 1.ª** y **Argentina 2.ª** de SICS, anunciados.
- [x] ~~ Criterio para gastar los **45 JSON semanales**~~ *(cerrada el 2026-11-01, ver tabla de resueltas)*: ¿qué partidos se priorizan?
      Con la Copa Ecuador solo en SICS, entra en la cuenta.

Del catálogo:

- [x] ~~ **Confirmar que la baja de `WG_004`**~~ *(cerrada el 2026-11-01, ver tabla de resueltas)* (Extremo · Juego al espacio,
      verticalidad) es deliberada y no un descuido al armar el archivo. Es el único
      criterio que desaparece y era de los que sí tenían dato (§3.2).
- [x] ~~ **Validar el reparto nuevo entre `GK_006` y `GK_007`**~~ *(cerrada el 2026-11-01, ver tabla de resueltas)*: "relación con la
      línea" cambió de criterio (§3.2) y hay que revisar las métricas de ambos.
- [x] *(cerrada el 2026-11-24: el mapeo se queda como está)* ~~**Validar el mapeo de los tres criterios añadidos desde el PDF**~~
      (`FB_016`, `WG_013`, `WG_014`): la traducción a métricas la propusimos
      nosotros, no viene del club. Con perfiles pesan más y de forma desigual:
      `WG_013` **16 %** en `Extremo de juego` y 10 % en `Extremo profundo`,
      `WG_014` 7 % y **23 %**, `FB_016` 2 % y 5 %.
- [ ] **Validar las tablas de puesto** → **material listo el 2026-11-01**: `analysis/Validacion_posiciones.xlsx` (`gen_validacion_posiciones.py`), las 17 posiciones a decidir con ejemplos de la Serie A y una columna para la decisión del club.: `config/puestos.yaml` (11 códigos
      `a_validar`) y `config/formaciones_sics.yaml` (16 sistemas, todos
      `a_validar`): ¿el doble pivote es Mediocentro o 2 altura? ¿Los carrileros son
      Lateral o Extremo? ¿El mediapunta abierto es Extremo o 3 altura? Decide el
      grupo de comparación de cada jugador, y en los rivales sale solo de aquí.
- [x] **Errata `DELANTERO DE POISICIÓN`** en la hoja `1.Criterios`: **cerrada,
      es errata** (autor, 2026-11-24).
      Se muestra como "Delantero de posición"; el rótulo literal del archivo queda
      guardado en `config/perfiles.yaml` (`rotulo_archivo`) para trazabilidad.
- [x] ~~ **Confirmar que el archivo lo cerró quien correspondía.**~~ *(cerrada el 2026-11-01: la versión final es la de septiembre con perfiles)* El libro del
      2026-09-14 lo modificó `STALIN JHAIR SANTILLAN TIBAN`; los anteriores los
      cerraba Yerai Canales. No es un problema, pero la ponderación de cuatro
      puestos cambió y conviene que el club lo dé por bueno explícitamente.

- [x] ~~**Qué componente de ML o redes neuronales lleva el TFM**~~ *(cerrada el
      2026-11-15)*: opción B con los módulos 4 y 5 del máster (scikit-learn y
      Keras), medida en §7.2 punto 25 → §5.20.
- [x] ~~**¿Se suma el módulo 6 (NLP)?**~~ **Sí, se suma al sistema** (decisión del
      autor, 2026-11-15): informes en texto generados desde los scores. Condiciones:
      el LLM redacta pero **no pone números** (se le pasan y se verifica que no diga
      ninguno que no exista), y ojo con mandar datos licenciados de SICS/Wyscout a
      una API externa.
- [ ] **Módulo 6: qué LLM y qué informes.** Sin decidir (el autor lo deja para
      después). Opciones de modelo: API externa (mejor español; salen los scores
      derivados, no los exports), local con Ollama (nada sale; sin GPU y 14 GB de
      RAM, lento y peor redacción) o los dos tras una interfaz común. Informes
      candidatos: ficha de un candidato, explicación de los parecidos, párrafo por
      jugador del informe del plantel.

### Resueltas (2026-11-01)

| Pregunta | Respuesta |
|---|---|
| ¿Se ofrece `Extremo profundo`? | **Sí, con los datos que haya.** Se ofrece midiendo lo que se puede (45 % del perfil con SICS, 33 % con Wyscout), y la cobertura se muestra → §4.13. |
| ¿Se contrata SkillCorner? | **No.** Los criterios que necesitan tracking se quedan sin dato (§5.16). |
| Jugadores de referencia por perfil | **No se van a pedir.** La validación queda en la sesión con el cuerpo técnico (§7.3), que serán reuniones continuas, no un hito. |
| Licencia por escrito de SICS y Wyscout | **No se persigue.** |
| EA FC y las listas del club en `Descargas_UC` | **No tienen importancia** para el sistema; quedan sin integrar. |
| Preguntas a SICS (`Goals Provoked`, F. Martínez, CSV de J24) | **No se hacen.** Se trabaja con lo que llega. |
| Baja de `WG_004` y reparto `GK_006` / `GK_007` | **Manda el último archivo de criterios del club, tal como está** (decisión del autor): `WG_004` queda fuera y `GK_006` / `GK_007` con sus nombres finales. Las dos versiones del archivo (la del 2026-08-25, cerrada por Yerai Canales, y la de perfiles del 2026-09-20, cerrada por Stalin Santillán) traen exactamente los mismos 91 criterios, así que da igual cuál se tome para esto. Los pesos por perfil solo están en la segunda. **La versión final es la del 2026-09-20 con perfiles** (confirmado por el autor el 2026-11-01): es la que usa el sistema. |
| JSON de partido de SICS | **No se esperan: SICS se usa solo con el CSV de temporada** (decisión del autor; no se ve factible conseguirlos). Los 13 criterios que dependen de las derivadas del JSON quedan sin dato en SICS y su peso se reparte (§5.18), como hoy. No se miden con los proxies del CSV que quedan (amarillas para `CB_005`, solo recuperaciones para `DM_002`, paredes y killer passes para `WG_003`): miden otra cosa (§5.16). Sin JSON tampoco hay 2 altura en SICS. |
| ¿Se juntan los torneos de SICS de una temporada? | **Sí, desde el 2026-11-28** (decisión del autor; sustituye al "no" del 2026-11-01): un solo ranking por liga y año, sumando los torneos (suma de sumas, §5.21), con el interruptor `juntar_torneos` en `config/temporada_sics.yaml`. Los indicadores por torneo se guardan aparte (`processed/sics_indicadores_torneos.parquet`) solo para el ML, que necesita los pares "mismo jugador, otro torneo" (§5.20); el dashboard aprende ahí la métrica y la aplica a la matriz anual. ~~**No** (decisión del autor).~~ SICS entrega un CSV por torneo (Uruguay: Apertura, Intermedio y Clausura; Colombia y Venezuela: Apertura y Clausura) y cada uno es su propio ranking. Wyscout, en cambio, es un bloque de 12 meses: al ponerlos lado a lado no miden el mismo período. |
| SICS de Panamá y Argentina 2.ª | Hace falta su **CSV de temporada de liga entera**. SICS sí tiene ligas de Concacaf (Costa Rica, El Salvador, Guatemala, Honduras), así que Panamá probablemente existe y el archivo llegó incompleto (2 equipos); Argentina 2.ª, sin confirmar que SICS la cubra. **Revisado de nuevo el 2026-11-02: los dos siguen mal** (§7.1). **Cerrado el 2026-12-05**: Argentina 2.ª llegó (alias añadido) y **Panamá no tiene datos en SICS**, se queda solo con Wyscout. |
| Factores de liga | ~~Propuesta provisional nuestra (2026-11-01)~~. **Respondido por el club el 2026-11-28** (`config/pesos_contexto.yaml`): Ecuador A 1,00 · Colombia 1,00 · **Paraguay 0,95** · Uruguay 0,85 · Argentina 2.ª 0,80 · **Perú 0,75** · Venezuela 0,65 · Ecuador B 0,60 · Panamá 0,50. Criterio: nivel competitivo medio. El club **añade Paraguay y Perú** porque está valorando jugadores de esas ligas. |

### Resueltas (2026-10-02)

| Pregunta | Respuesta |
|---|---|
| ¿Qué hacer con el peso huérfano? | **Renormalizar.** Lo que el proveedor no mide se sabe de antemano: sale del vector y su peso se reparte en proporción entre lo medible, aunque desfavorezca a algún puesto → §4.13, §5.18. |

### Resueltas (2026-09-27)

| Pregunta | Respuesta |
|---|---|
| ¿Formato de entrega? | **Dashboard en Streamlit, local.** Sustituye al PDF → §5.13. |
| ¿Hace falta machine learning? | **Sí, es requisito del TFM** y lo central del trabajo. Qué componente es sigue abierto → §1, §6. |

### Resueltas por el club (2026-09-20)

| Pregunta | Respuesta |
|---|---|
| ¿Cada puesto tiene un solo perfil? | **No.** 12 perfiles sobre 8 puestos: Central, Lateral, Extremo y Delantero tienen dos → §3.4. |
| ¿Los cuatro puestos sin perfil son un pendiente? | **No, es definitivo.** Arquero, Mediocentro, 2 altura y 3 altura no se subdividen → §3.4. |
| ¿Un perfil puede cambiar la lista de criterios del puesto? | **No.** Solo cambia los pesos: mismos `criterio_id`, mismo orden. Verificado en los 12 → §3.4. |
| ¿Qué pasa con la ponderación del 2026-08-30? | **Queda sustituida entera.** En los cuatro puestos con perfil el club reescribió también los pesos del primero → §3.4. |
| ¿Cómo se ordena el ranking por defecto? | **Media simple de los perfiles del puesto**, equiponderada, más la opción "Ordenar por perfil X" → §5.19. |
| ¿Se completa la columna `SUPER DESTACADAS`? | **No. Queda descartada, no es un pendiente.** La priorización del club son los pesos por criterio, y nada más → §4.11. |

### Resueltas por el club (2026-08-30)

| Pregunta | Respuesta |
|---|---|
| Catálogo y nombres definitivos | Manda `criterios_finales.xlsx`, para los ocho puestos. 91 criterios; baja `WG_004` → §3.2. **Superada el 2026-09-20**: manda el archivo con perfiles, con la misma lista de criterios. |
| Ponderación de los criterios | Entregada, los ocho puestos, cada uno suma 100 %. **Superada el 2026-09-20**: sustituida por los 12 perfiles → §3.4. |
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
| Lateral/extremo por lado y subroles | No se distingue por lado; los **arquetipos** se dejan emerger de los datos → §5.10, §5.11. **Matizada el 2026-09-20**: el club sí define perfiles con nombre, que son otra cosa —pesos, no etiquetas de jugador— → §3.4, §5.19. |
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

### 7.1 Pendiente hoy (al 2026-11-03) — para retomar

**De terceros: datos**

| # | Qué | Estado |
|---|---|---|
| 1 | ~~Wyscout de liga sin el mínimo de 400'~~ **Cerrado el 2026-12-05 (decisión del autor): se trabaja con lo que hay.** Wyscout no calcula los valores /90 ni los % por debajo de 400' (verificado: corte exacto en las diez ligas, y vacíos, no 0); debajo solo trae 37 de 115 columnas, 11 de las 45 que usa el sistema. Esos jugadores no se puntúan en Wyscout; los de ligas con SICS siguen teniendo su score de SICS, que no tiene mínimo | — |
| 2 | ~~SICS de Panamá y Argentina 2.ª~~ **Cerrado el 2026-12-05.** Argentina 2.ª llegó bien (Primera Nacional, 36 equipos). **Panamá no tiene datos en SICS**: se evalúa solo con Wyscout | — |
| 3 | Actualizar los exports (SICS y Wyscout) cada cierto tiempo | Sin acordar. Los de hoy llegan a octubre |

**Del club: la reunión** (material en `analysis/Agenda_reunion_club.xlsx`, §8)

| # | Qué | Material |
|---|---|---|
| 4 | ~~Factores de liga~~ **Respondido el 2026-11-28** (§6, resueltas 2026-11-01) | `config/pesos_contexto.yaml` |
| 5 | ~~Validar las 17 posiciones dudosas~~ **Respondido el 2026-11-28**: confirmadas todas como están (carrilero y full back = lateral, perfil ofensivo; doble pivote = mediocentro; mediapunta abierto = extremo; lateral de línea de 5 = lateral, central si es del eje; segundo delantero = delantero; Attacking Midfielder = 3 altura). **Dos con "depende"** del uso táctico: medio centro de un medio de dos (`LCMF`/`RCMF`) y volante por banda de SICS (`Left/Right Midfielder`), que el dato no distingue | `config/puestos.yaml` |
| 6 | ~~Revisar cómo se mide cada criterio~~ **Cerrado el 2026-11-24: se queda como está** (incluidos `DM_002`, `CB_001` = `CB_004` en Wyscout, continuidad y `FB_016` / `WG_013` / `WG_014`) | — |
| 7 | ~~Sentido de los indicadores de estilo~~ **Cerrado el 2026-11-24** (autor): fueras de juego (`ST_004`) pasa a "más es mejor", porque el club lo pone como KPI de atacar el espacio; los demás siguen descriptivos (se muestran, no puntúan), porque el Excel de mapeo del club dice que dependen del estilo (arquero corto/largo, ritmo) o no da dirección (faltas) | — |
| 8 | ~~Revisiones con el cuerpo técnico~~ **En curso desde el 2026-11-24**: ya se está hablando con ellos; no es un pendiente | `Informe_plantel_Cato.xlsx` |

**Nuestro, sin esperar a nadie**

| # | Qué |
|---|---|
| 9 | ~~El modelo neuronal del TFM~~ **Hecho el 2026-11-15** (§7.2 punto 25). Queda: **revisar el borrador de la parte de ML de la memoria** (`analysis/Memoria_ML.md`, 2026-11-15), y el **módulo 6 (NLP)**, que se suma: falta decidir modelo e informes (§6) |

**Cerrado, no volver a plantearlo** (§6, resueltas 2026-11-01): SkillCorner, jugadores de
referencia, licencia, EA FC, preguntas a SICS, JSON de SICS (no se esperan), `WG_004` y
`GK_006`/`GK_007` (manda el archivo de septiembre con perfiles), `Extremo profundo` (se
ofrece), juntar torneos de SICS (no).

### 7.2 Empezar sin esperar respuesta

8. ~~**`git init`.**~~ **Hecho el 2026-08-30.** Repositorio local + copia privada
   en `github.com/EioFlc14/uc_scout`. Los insumos de `data/` están versionados
   ahí: si en algún momento entra un colaborador que no deba ver los datos crudos
   de los proveedores, hay que separarlos antes de darle acceso.

9. **Descargar partidos desde ya.** Hoy hay uno. Con ~45 JSON por semana de
   margen, empezar por **todos los partidos de la Cato de la temporada**: son a la
   vez el conjunto de validación (§7.3) y el puente de calibración entre
   proveedores (§5.3). Coste casi cero y gana semanas. La Copa Ecuador solo está
   en SICS (§4.12), así que esos partidos hay que sacarlos de ahí sí o sí.

10. ~~**Parser del JSON**~~ **Hecho el 2026-09-27**: `src/uc_scout/ingest/sics_json.py`
   → `data/interim/sics/<partido_id>_eventos.parquet` y `_alineaciones.parquet`.
   Una fila por evento, con tags, jugador, receptor, equipo, coordenadas Norm (y
   crudas con sufijo `_raw`), punto de línea de gol, período, **tiempo continuo**
   (`t_ini_s`, `t_fin_s`), `id_grupo` y la marca `es_espejo`. La duración de cada
   período es el final de su último evento, **una aproximación**: el JSON no trae
   el pitido final. Se ejecuta con
   `uv run python -m uc_scout.ingest.sics_json <archivo.json>`.

   **Aceptación, `tests/test_sics_json.py`, 9 tests en verde:** reproduce
   **exactamente** el CSV de SICS en pases, pases precisos, tiros, dribles,
   killer passes **y recuperaciones** para los 12 jugadores (§4.2); 3.081
   eventos, 46 tipos, 85 tags, 567 sin jugador, las 31 `Pressure` sin jugador y
   31 jugadores con eventos (§4.1).

10b. ~~**Minutos jugados y parser de Wyscout.**~~ **Hecho el 2026-09-27.**

   - `src/uc_scout/metrics/minutos.py`: entra en 0 (titular) o en su
     `Player In`; sale en el primero de `Player Out` / `Red Card`, o al final.
     **Reproduce exacto el `Play Time` del CSV, redondeado al minuto, en los 12
     jugadores** (`tests/test_minutos.py`); las dos rojas de Libertad cortan bien.
   - `src/uc_scout/ingest/wyscout_xlsx.py`: export "Player stats" → tabla
     jugador × partido, identidad desde el nombre del archivo, pares de
     encabezado desdoblados con `config/export_wyscout.yaml`. Verificado contra
     §4.4 (188 filas, 72 columnas, 13 competiciones, 4 posiciones nulas) y los
     valores de §4.3; **las métricas que cita `mapeo_wyscout.yaml` existen todas**
     (`tests/test_wyscout_xlsx.py`).

11. ~~**Migrar catálogo, pesos y mapeo a `config/`.**~~ **Hecho el 2026-08-30,
    ampliado con perfiles el 2026-09-20**, con `analysis/gen_config.py`, que es
    reproducible y verifica lo que emite:

    | Archivo | Qué lleva |
    |---|---|
    | `config/criterios.yaml` | los 91 criterios con nombre final y **`peso_defecto`**, la media de los perfiles del puesto; los 8 puestos suman 1.00 (verificado) |
    | `config/perfiles.yaml` | **los 12 perfiles y su vector de pesos**; cada uno suma 1.00 (verificado) |
    | `config/mapeo_wyscout.yaml` | criterio → columnas de Wyscout, con su fidelidad |
    | `config/mapeo_sics.yaml` | criterio → columnas del CSV y referencias al eventing |
    | `config/diccionario_*.yaml` | nombre citado por el club → columna real, por proveedor |
    | `config/export_wyscout.yaml` | los 21 pares de encabezado combinado del export → nombre de cada columna (2026-09-27); el generador falla si no coinciden con el export real |
    | `config/pesos_contexto.yaml` | factores por liga y equipo, los define el club. **Desde el 2026-10-04 se edita a mano**: el generador ya no lo toca, para no borrar sus números (§7.2 punto 20) |
    | `config/filtros.yaml` | filtros a demanda (§5.9), apagados por defecto |

    **Un mapeo por proveedor**, como exige §5.1. Mover una métrica de criterio o
    sacarla de todos es editar el YAML (§5.17); añadir o repesar un perfil, editar
    `perfiles.yaml` (§5.19). Falta añadir el proveedor que entre después
    —SkillCorner, Opta— como un `mapeo_<proveedor>.yaml` más.

    El generador **relee el Excel del club y falla si `catalogo.py` se ha
    desincronizado de él** — comprobado provocando el fallo.

12. ~~**Regenerar los Excel de `analysis/`.**~~ **Hecho el 2026-09-20**: los cuatro
    corren sobre el catálogo de 91 sin un solo número distinto —el catálogo no
    cambió—, y se suma `analysis/gen_perfiles.py` →
    **`analysis/Perfiles_y_cobertura.xlsx`**, que es la cobertura ponderada por
    perfil (§4.10) y el material para llevarle §4.13 al club.

10c. ~~**Puestos, CSV de SICS y motor estadístico.**~~ **Hecho el 2026-09-27.**

   - `config/puestos.yaml` + `src/uc_scout/puestos.py`: código de posición →
     puesto del club; puesto de temporada = el de más minutos, con su cuota. Un
     código desconocido no se adivina. En Wyscout, varios códigos en un partido
     reparten los minutos a partes iguales, porque el orden de los códigos no está
     documentado. **11 correspondencias van `a_validar` por el club.** Un test
     comprueba que las marcas `visto` coincidan exactamente con los códigos de las
     muestras.
   - `src/uc_scout/ingest/sics_csv.py`: corrige el desalineado de §4.5 y extrae el
     año de nacimiento de `Citizenship`. Es la única fuente de posición detallada
     en SICS: el JSON solo trae 4 macropuestos, que además **no siempre coinciden
     con los del CSV** (Mejía es `Midfielder` en el JSON y `Forward` en el CSV).
   - `src/uc_scout/scoring/estadistica.py`: Beta-Binomial, Gamma-Poisson y
     percentil de rango medio (§5.21). Probado contra el ejemplo de §5.21 y contra
     simulaciones con la verdad conocida: recupera el prior y reduce el error
     frente a la tasa cruda.

13. ~~**Tabla maestra de jugadores**~~ **Hecha el 2026-09-27** para SICS ↔ Wyscout
    (`src/uc_scout/maestra.py`, correcciones en `config/maestra_manual.yaml`):
    enlaza A. Londoño con su id de SICS, marca los homónimos como `conflicto` y no
    los enlaza. Transfermarkt, pendiente. Texto original del punto:
    SICS id ↔ nombre Wyscout ↔ Transfermarkt id,
    resuelta por nombre + año de nacimiento + club (§4.6). Con más proveedores en
    juego el problema crece, no se encoge: conviene resolverlo con los pocos
    jugadores que hay ahora.

14. **Hecho a medias el 2026-09-27: los 21 criterios del bloque 1, con motor de
    scoring de punta a punta.** Lo que hay:

    - **Recetas JSON → columna del CSV** (`analysis/gen_recetas.py` →
      `config/recetas_sics_json.yaml`), por §4.2: el JSON es la fuente primaria
      de los conteos. Cada receta la escribe una persona con criterio semántico
      (no por búsqueda ciega: con un partido, columnas casi vacías coinciden con
      recetas absurdas) y el generador **calcula su estado** contra los pares
      JSON + CSV del mismo partido. **47 `verificadas`** (exactas en los 12
      jugadores y con ≥ 3 jugadores con valor > 0), **16 `coherentes`** (exactas
      pero con poca evidencia; se sigue usando el CSV) y **0 fallidas**. Hallazgos:
      los totales de duelos son `Duel Won` + `Duel Lost` con el tag del tipo; "en
      campo propio" es `x_ini < 52,5`; "en el área" es el **punto final** del pase
      dentro del área rival. **Los `Touches…` no se reproducen con ninguna
      combinación de hasta 4 tipos de evento**: salen del CSV.
    - **`Shot Quality` = `xGOT − xG` exacto** en la muestra: es aditiva y es
      justo el KPI de `ST_006`.
    - **El CSV de J24 es solo de la Cato**, no de los dos equipos. Con el JSON los
      conteos existen para los 31 jugadores; lo que sale del CSV (xG, toques,
      **puesto**) solo para 12. **Sin CSV no hay puesto en SICS**, y un jugador sin
      puesto no se puede evaluar. Es un argumento directo para la opción D de §5.20.
    - **Indicadores** en `config/indicadores_sics.yaml` y
      `config/indicadores_wyscout.yaml`. Un test exige que solo usen métricas del
      mapeo de ese criterio y que toda métrica del mapeo se use o se justifique en
      `no_usadas` (§4.11). Dos asimetrías del mapeo salen a la luz: `DM_005` en
      SICS y `DM_003` en Wyscout traen la métrica "lograda" sin el total, así que
      el % no es calculable (§5.17, a revisar).
    - **Motor** (`src/uc_scout/scoring/motor.py`): temporada → shrinkage →
      percentil en liga × temporada × puesto → criterio → perfil, con
      `proveedor`, `perfil` y `version_config` (huella de `config/`) en cada fila.
      Un nulo en un partido anula esa columna en la temporada; un indicador sin
      dato deja el criterio `sin_dato`, no se promedia lo que haya. Cada criterio
      sale con estado `medido` / `sin_dato` / `no_mide` / `sin_indicadores_aun`.
    - **Probado, no validado**: caso sintético con ganador conocido, invariantes
      (reparto proporcional del peso no medible, el defecto es la media de los
      perfiles) y corrida real
      sobre las dos muestras. Con un partido los grupos son de 1-3 jugadores: los
      números no significan nada todavía.

    **Ampliado el 2026-10-04 (tanda 1 de los criterios restantes):**

    - **Wyscout: los 55 criterios que puede medir tienen indicadores.** Incluye
      `CB_001`, `CB_005`, `FB_001`, `FB_004` y `DM_002` con sus agregados: sin
      coordenadas, es todo lo que Wyscout tendrá nunca para ellos.
    - **SICS: 58 de 73.** Faltan 15 que van a la **tanda 2**, porque su esencia es
      una zona o una secuencia y con agregados repetirían otro criterio del mismo
      puesto: `CB_001`, `CB_005`, `FB_001`, `FB_004`, `FB_007`, `FB_009`, `FB_014`,
      `DM_002`, `DM_008`, `SH_004`, `SH_010`, `TH_001`, `WG_003`, `WG_007`,
      `ST_005`. Necesitan métricas derivadas en `src/uc_scout/metrics/`.
    - **Recetas nuevas** (48 verificadas, 24 coherentes, 0 fallidas): paradas, con
      la mano, tiros a puerta recibidos y atajados, goles recibidos, saques con la
      mano, duelos ganados con falta, goles por zona y de cabeza. El motor de
      recetas acepta ahora `espejo` (contar solo `… Against`) y `sin_tags`.
      Hallado: **un `Shot Against` bloqueado lleva como jugador al defensor que
      bloquea, no al arquero**; sin excluirlos, los tiros recibidos del arquero no
      cuadran con el CSV.
    - **Decisiones de indicador que conviene revisar con el club (§5.17):**
      `Aggression Index` queda fuera de todos los criterios porque es un índice por
      partido y no se suma; los `Set Pieces Conceded` quedan fuera por definición
      sin confirmar (0 para todos, sin jugador en el JSON), así que `CB_011` y
      `FB_010` miden hoy solo el juego aéreo; los `Set Pieces:` de `CB_010` cuentan
      al lanzador, no al rematador. Seis criterios de continuidad en Wyscout y
      `TH_009` en ambos traen la métrica "lograda" sin el total: va como volumen.
      Más indicadores de estilo con `sentido: sin_definir` (reparto mano/pie del
      arquero, fueras de juego, faltas).

    **Tanda 2, el 2026-10-04: SICS completo (73 de 73 medibles).** Los 15 criterios
    cuya esencia es zona, secuencia o ventana usan **28 métricas derivadas del
    JSON** (`src/uc_scout/metrics/derivadas.py`, parámetros y definiciones en
    `config/derivadas_sics.yaml`): acciones defensivas en el área propia, duelos
    del central fuera de su posición, acciones tras centro o pared rival, pases
    durante una fase de presión rival, segundas jugadas y contrapresión, tiempo de
    retención y pases progresivos, recepciones entre líneas y si sigue hacia
    delante, carril interior, recepciones en el área desde el lado contrario,
    conexiones con compañeros del mismo carril y decisiones en el área rival.

    - **Son propuesta, no verificación.** No hay columna del CSV contra la que
      compararlas; los tests (`tests/test_derivadas.py`) comprueban las
      convenciones del dato (§4.1) y la coherencia interna. Las zonas y ventanas
      son parámetros editables, y conviene revisarlas con el club: "entre líneas"
      es hoy todo el campo rival por delante del área y dentro de su ancho, lo que
      da 219 recepciones en un partido.
    - Un test exige que cada derivada **implemente un `deriv:` del mapeo de ese
      criterio**: la derivada hace calculable lo que el mapeo ya pedía, no añade
      un criterio nuevo.
    - Nuevo tipo de indicador `cociente` (Σ num / Σ den sin shrinkage) para razones
      que no son tasas de éxito, como los segundos por recepción.
    - **Control del ritmo** (`DM_008`, `SH_010`): el tiempo de retención y el % de
      pases progresivos van con `sentido: sin_definir`, porque pausar y acelerar
      son las dos caras del criterio. Puntúan el volumen de pases, de toques, de
      pases progresivos y el xT.
    - Segundas jugadas: SICS casi no registra la recuperación tras un duelo aéreo
      (la mitad no tiene ninguna en 15 s), así que la métrica sale escasa.

    **Pendiente, sin decisión en este documento:** método de shrinkage para las
    métricas de modelo (xG, xT…), que no son conteos y pueden ser negativas; hoy
    van sin shrinkage. Y el sentido de los indicadores de estilo (`sentido:
    sin_definir`, p. ej. reparto de saques cortos/largos del arquero), que se
    muestran pero no puntúan.

    Texto original del punto: **Fórmula de cada criterio**, empezando por los **21 que ambas fuentes cubren
    completos** (§4.7, bloque 1) y priorizando dentro de ellos **por peso máximo
    entre perfiles**: un criterio que pesa 3 % en un perfil y 17 % en otro es tan
    urgente como uno que pesa 17 % en los dos. La columna "Cómo se calcula (KPI)"
    de `Metricas_por_criterio.xlsx` es el punto de partida.

16. ~~**Pipeline en lote y dashboard.**~~ **Hecho el 2026-10-04.**

    - `src/uc_scout/pipeline.py`: recorre `data/raw/<proveedor>/`, empareja cada
      JSON de SICS con sus CSV **por el id de partido del nombre de archivo**
      (convención de §8; varios CSV por partido se concatenan), puntúa con el
      motor y escribe en `data/processed/` los scores por indicador, criterio y
      perfil, los minutos de temporada, los jugadores y un `manifiesto.json` con la
      versión de config. Un JSON sin CSV se procesa, pero sus jugadores no tienen
      puesto. `uv run python -m uc_scout.pipeline`.
    - `src/uc_scout/demo.py`: **liga sintética** (10 equipos, 30 jornadas, 240
      jugadores) con las columnas de los indicadores, niveles tomados de la
      muestra real, y el mismo motor. Marcada como sintética en la liga, los
      nombres y el manifiesto; el dashboard lo avisa en cada página. Sirve para
      desarrollar y enseñar mientras no hay partidos. No reproduce correlaciones
      entre columnas ni diferencias entre puestos. `uv run python -m uc_scout.demo`.
    - `src/uc_scout/app/`: dashboard. Lee `data/processed/` y no recalcula nada.
      Barra lateral: proveedor, liga, temporada, puesto, perfil (por defecto
      primero) y filtros de minutos, edad y pie. Pestañas: **Ranking** (con la
      parte del perfil que mide el proveedor y los criterios sin dato listados
      aparte), **Ficha del jugador** (criterios con su peso del club y el
      aplicado, e indicadores con valor, valor ajustado y percentil) y
      **Cobertura** (§4.10). `uv run streamlit run src/uc_scout/app/app.py`.
    - Un test recorre el dashboard entero —2 proveedores × 8 puestos × todos los
      perfiles— sobre una demo generada al vuelo.

17. ~~**Esqueleto del componente de ML, opción B.**~~ **Línea base hecha el
    2026-10-04** (`src/uc_scout/ml/`, scikit-learn):

    - `matriz.py`: jugador × criterio con el score 0-100, **un proveedor y un
      puesto por matriz** (§5.2, §5.19), sin los `no_mide`. Un `sin_dato` se imputa
      con 50 y se cuenta; con más del 25 % imputado, la fila se descarta. **Los
      criterios con scores idénticos se colapsan**: en Wyscout `FB_001` y `FB_004`
      se miden igual, y duplicados pesaban doble y fabricaban grupos.
    - `similaridad.py`: coseno sobre scores centrados en 50, opcionalmente
      ponderado por el vector de un perfil; cada resultado dice en qué criterios
      coinciden más.
    - `arquetipos.py`: PCA + k-means por puesto, **sobre la forma del perfil y no
      su nivel** (a cada jugador se le resta su media; si no, el clustering
      separaba buenos de flojos, cosa que ya hace el ranking). Se declaran
      **fiables** solo si (1) la silueta ≥ 0,25, (2) **supera el p95 de una
      referencia nula** —gaussianas con la misma covarianza—, y (3) la estabilidad
      al remuestrear da ARI ≥ 0,75. La referencia nula hace falta porque una
      métrica repetida en varios criterios (Despejes, en cuatro del central de
      Wyscout) crea un eje continuo que k-means corta en dos, de forma estable y
      con buena silueta, sin que haya arquetipos.
    - Validación: con tres arquetipos **sembrados** los recupera (ARI > 0,9); con
      ruido, con un eje continuo o con solo diferencias de nivel, dice que no hay
      arquetipos. **En la liga demo no encuentra ninguno fiable**, que es lo
      correcto porque la demo no los tiene. Incluye el cruce con los perfiles del
      club (§5.10).
    - Dashboard: pestaña **Parecidos**, con los parecidos a un jugador y el
      estado de los arquetipos de su puesto. Si no son fiables, no se muestran.

    **Lo que falta para el TFM:** el modelo neuronal (autoencoder u otro embedding)
    medido contra esta base, y datos reales para validarlo.

18. ~~**Puesto para los dos equipos, proveedores lado a lado y trazabilidad.**~~
    **Hecho el 2026-10-04.**

    - **Puesto desde el JSON** (`config/formaciones_sics.yaml`,
      `puestos.puesto_sics_json`). El JSON trae el sistema de cada equipo
      (`4-2-3-1`) y la casilla de cada titular (`module_position`): casilla 1 el
      arquero, después cada línea de atrás hacia delante. **Coincide con el CSV en
      los 12 jugadores que el CSV trae**, titulares y suplentes. Los suplentes
      heredan la casilla del reemplazado (pares `Player Out` → `Player In`).
      **Resuelve el hueco de §7.2 punto 14: los rivales ya tienen puesto**, y en la
      muestra los evaluables pasan de 12 a 31. Si el CSV trae al jugador, manda el
      CSV; la columna `origen_puesto` dice de dónde salió (`csv`, `casilla`,
      `heredado`). Se marca `…_dudoso` cuando el macropuesto del JSON no encaja con
      el puesto de la casilla: en la muestra, los dos "Forward" que Libertad usa de
      carrileros en su 5-4-1, y delanteros que entran por un mediocentro o un
      lateral. **No es ML**: con 12 etiquetas un modelo sería peor que la regla. 16
      sistemas en la tabla; uno desconocido no se adivina. **Todos `a_validar`** por
      el club (doble pivote, carrileros, mediapuntas); solo el 4-2-3-1 está
      verificado. Limitación: el JSON da solo el sistema inicial; un cambio táctico
      durante el partido no se ve.
    - **Tabla maestra en el pipeline**: con datos de los dos proveedores, se
      construye y se guarda en `processed/maestra.parquet`. El dashboard la usa en
      la ficha: **el mismo jugador con SICS y con Wyscout, en columnas separadas,
      sin promediar** (§5.2).
    - **Trazabilidad hasta el partido** (§5.15): `processed/<proveedor>_partidos.parquet`
      guarda jugador × partido con las columnas crudas de los indicadores. En la
      ficha, cada criterio muestra de qué partidos sale y la suma de temporada.

19. ~~**Transfermarkt** (§5.14).~~ **Hecho el 2026-10-04.**

    - `src/uc_scout/ingest/transfermarkt.py`: búsqueda y perfil. Toda la red pasa
      por un solo método, con **6 s entre peticiones y caché de 30 días** en
      `data/raw/transfermarkt/` (`config/transfermarkt.yaml`). `robots.txt` de
      transfermarkt.es permite todo (`User-agent: * / Allow: /`, consultado el
      2026-10-04). Del perfil se lee: nacimiento, altura, pie, nacionalidad,
      posición, agente, club, fichaje, contrato, **cesión** y valor de mercado con
      su fecha.
    - **Enlace**: apellido + inicial (como la tabla maestra), contrastado con el
      año de nacimiento si lo tenemos, y el club para desempatar. Varios
      candidatos → `conflicto`, no se enlaza. Correcciones en
      `config/maestra_manual.yaml`, sección `transfermarkt` (`forzar` / `impedir`).
    - `src/uc_scout/mercado.py`: enriquece `processed/<proveedor>_jugadores` →
      `processed/mercado.parquet`, acumulando entre corridas.
      `uv run python -m uc_scout.mercado [--equipo CATOLICA] [--limite N]`. Dos
      peticiones por jugador: un club son minutos, una liga, más.
    - **Probado contra el sitio real** con 3 jugadores de la Cato: los 3 enlazados
      `auto`. Hallado: un apóstrofo en el nombre de SICS (`JOSE'`) dejaba la
      búsqueda vacía; la consulta va ahora sin tildes ni apóstrofos. Los tests no
      usan la red: leen dos páginas guardadas en `tests/fixtures/transfermarkt/`.
    - Dashboard: **filtro de costo** (§5.9) por valor de mercado, valor y contrato
      en el ranking, y en la ficha valor, contrato, cesión, agente y club de
      Transfermarkt. El valor es una referencia, no el costo de un traspaso.

20. ~~**Rendimiento, documento regenerable y ajuste por liga y equipo.**~~
    **Hecho el 2026-10-04.**

    - **Métricas derivadas vectorizadas**: de 4,4 s a 0,23 s por partido, con
      resultado **idéntico celda por celda** a la versión con bucles. Un test fija
      los totales de la muestra para que ninguna optimización los cambie sin verse.
    - **Documento del gerente regenerable**: `analysis/doc_metricas_cuerpo.md` (texto
      a mano, con marcadores) + `analysis/gen_doc_metricas.py` →
      `Metricas_nuevas_y_decisiones.md`. Umbrales, pesos y número de criterios
      salen de `config/`; un marcador desconocido hace fallar el generador.
    - **Ajuste por liga y equipo** (§5.4), `src/uc_scout/scoring/contexto.py`:
      *score ajustado = score × factor de liga × factor de equipo*, a la escala de
      la liga de referencia (Serie A, factor 1). Se aplica al consultar: cambiar un
      factor no reprocesa nada. **Liga sin factor no entra y nunca se supone 1**;
      equipo sin factor, 1. El ajustado no se recorta a 100. Cada liga y equipo
      lleva sus **alias por proveedor** (SICS dice `LIGAPRO SERIE A`, Wyscout
      `Ecuador. Liga Pro`). Dashboard: interruptor **"Comparar entre ligas"** que
      junta las ligas con factor y muestra score, factores y ajustado —el ajustado
      nunca solo— y lista las ligas que quedan fuera con el motivo.
      **Lo único que falta son los números del club** en `config/pesos_contexto.yaml`.
      **Un solo peso por liga, igual para todos los puestos y criterios**
      (decidido el 2026-10-08): no se desglosa por liga × puesto.

21. ~~**Datos reales: CSV de temporada de SICS y Wyscout por plantel.**~~
    **Hecho el 2026-10-12.** Ver §2 para qué se descargó.

    - **CSV de temporada** (`sics_csv.parsear_temporada`): columnas 1-4 **bien
      alineadas** (no como el de partido, §4.5); liga y temporada salen del nombre,
      `sics_temporada_<liga>_<temporada>_….csv`, con guiones por espacios. Sin id
      numérico: la clave es **nombre + año de nacimiento**, `LONDONO AZARIAS ('01)`.
      Vacío = 0, salvo columnas vacías en todo un archivo de ≥ 100 jugadores, que
      quedan sin dato (`Set Pieces Conceded…` en todas; **`Goals Provoked` en Serie A
      y Argentina, no en Serie B** → `ST_008` sale sin dato para todos los
      delanteros de esas ligas).
    - **Traspasos**: SICS pone todos los minutos de la temporada en UNA fila y deja
      la del otro equipo vacía — y la vacía puede ser la del equipo actual (Danny
      Luna: minutos en Aucas, fila vacía en Delfín). Esas filas no se puntúan, pero
      la tabla maestra las usa.
    - **Pipeline con los tres tipos a la vez.** Por liga × temporada, **si hay CSV
      de temporada, esa es la base**; los JSON de esa liga no se suman encima. Solo
      aportan las **28 métricas derivadas**, y solo al jugador cuyos JSON cubren el
      ≥ 95 % de sus minutos de temporada (`cobertura_json_temporada` en
      `config/derivadas_sics.yaml`); si no, quedan nulas. Hoy no hay JSON, así que
      **los 15 criterios de la tanda 2 salen sin dato** en las cuatro ligas — baja la
      `cobertura` del jugador, no se renormaliza (§5.18): lateral 0,55, central
      0,65, extremo 0,69. Una liga que solo tiene JSON se procesa como antes.
    - **Wyscout por carpetas de plantel**: `jugador_id` = carpeta/nombre, porque
      **hay dos "B. Carabalí" distintos** (Barcelona y Aucas). El nombre del archivo
      puede llevar o no " - Wyscout". El equipo del jugador se deduce de sus
      partidos (`equipo_por_temporada`).
    - **Tabla maestra por temporada** (`maestra.construir_por_temporada`): misma
      temporada + mismo equipo (de sus partidos de Wyscout, o la carpeta de descarga)
      + nombre compatible con el nombre completo de SICS. **97 de 117 enlazados
      solos, 1 manual** (D. Clavijo ↔ `CLAVIJO EMILIANO`, misma plantilla y 1.459 /
      1.455 min), 19 sin enlace: casi todos sin minutos en Serie A 2026.
    - **Hallazgo: SICS no trae a Facundo Martínez** (Cato, 1.114 min en Wyscout) en
      el CSV de temporada, igual que faltaba en el de J24 (§4.2). Es sistemático.
    - **Puestos**: el CSV de temporada trae `Left/Right Full Back` y `Left/Right
      Midfielder`, añadidos a `config/puestos.yaml` como `a_validar`. **SICS no tiene
      posición de interior**: no hay grupo `2 altura` en ninguna liga SICS; todo cae
      en `Defensive Midfielder` → Mediocentro (87 en Serie A).
    - Resultado: **1.669 jugadores evaluables en SICS**, grupos de 19 a 87 por
      puesto en Serie A. Primer ranking real de la Cato contra la liga entera.
    - **ML**: la matriz jugador × criterio (`ml/matriz.py`) quita y anota
      (`sin_dato`) los criterios sin dato en todo el puesto. Imputados con 50,
      dejaban a cada lateral y extremo por encima del 25 % y la matriz vacía; la
      pestaña "Parecidos" se caía. Verificado recorriendo el dashboard con los datos
      reales: todas las ligas y puestos, sin errores.

22. ~~**Segunda descarga: 14 países de SICS y los 16 planteles de Serie A en
    Wyscout.**~~ **Hecho el 2026-10-25.** Inventario en §2.

    - **CSV de SICS en español** (`config/sics_csv_es.yaml`, `sics_csv.traducir`):
      mismo export de 142 columnas con encabezados traducidos **y reordenados**, y
      posición, macropuesto y pie en español. Se traduce al leer; el resto del
      sistema sigue en inglés. El diccionario es biyectivo con el export en inglés
      (verificado en los 23 archivos) y un encabezado desconocido hace fallar la
      lectura. **`Despejes` es `Claims`**, no despejes: ocupa su lugar en el bloque
      del arquero y solo la tienen los porteros. SICS sigue sin despejes (§4.8).
    - **El centrodelantero llega sin posición detallada** en el export en español
      (30-90 por liga): `macro_si_vacio: Forward → Delantero` en
      `config/puestos.yaml`, a validar. Los `sin_puesto` bajan a 0-13 por liga.
    - **Columnas vacías por liga**: `Goals Provoked` en 17 de 27 (→ `ST_008` sin
      dato ahí); los `Set Pieces Conceded…` en todas. **Bolivia Clausura viene con
      un export recortado** (sin xT, toques, duelos ofensivos/defensivos ni pases del
      arquero): 41 criterios sin dato. Se deja dentro: baja la `cobertura` (§5.18).
    - **Wyscout**: un partido sin marcador (Perú 2025) ya no tumba la ingesta
      (goles nulos). Un export con otra plantilla —la de arquero de `R. Perea`— o
      `Player stats undefined` (7: Wyscout no puso el nombre) **se descartan y se
      listan en el manifiesto**, no tumban el pipeline. **`A. Mina (1)`** no es una
      copia: son homónimos del mismo plantel (dos "A. Mina" en Emelec). El ` (1)` va
      al `jugador_id` y sale del nombre.
    - **Tabla maestra**: nueva alternativa de nombre, dos apellidos en Wyscout y uno
      en SICS (`A. Chére Ayoví` ↔ `CHERE ANTONY`). Resultado: **374 auto, 1 manual,
      10 conflicto** (homónimos reales), **174 sin enlace**, de los que 105 son
      Argentina 2.ª, que no tiene CSV de SICS.
    - **Rendimiento**: con 27 ligas la tabla maestra comparaba cada partido de
      Wyscout con cada fila de SICS (45 millones de llamadas, 56 % del tiempo). Ahora
      compara contra los equipos distintos de cada año: **de ~5 min a 31 s, con
      resultado idéntico**. Pipeline completo: 9 min 13 s → 6 min 17 s; lo que queda
      es el scoring.
    - Resultado: **7.814 evaluables en SICS** (27 liga × temporada), 559 en Wyscout.

23. ~~**Informe del plantel, hueco de grupo, motor más rápido y export de liga de
    Wyscout.**~~ **Hecho el 2026-10-25.**

    - **Informe para el cuerpo técnico** (§7.3): `analysis/gen_informe_cato.py` →
      `analysis/Informe_plantel_Cato.xlsx`. Los jugadores de la Cato contra toda la
      Serie A 2026, SICS y Wyscout lado a lado (nunca promediados), por perfil, criterio
      a criterio, y una hoja "Para la sesión" con sus 3 criterios más altos y más bajos
      para preguntar si coincide con lo que ven. Usa las funciones del dashboard: mismos
      puntos y posiciones que el ranking. **El equipo se toma del CSV de temporada de la
      Serie A**, no del de más minutos: los que juegan sobre todo en el filial (San
      Antonio) salían de San Antonio. Ojo: **en SICS hay dos "UNIVERSIDAD CATOLICA"**, la
      de Ecuador y la de Chile.
    - **Hueco de grupo** (§5.18, matiz del 2026-10-25), con test.
    - **Error corregido en Wyscout**: en el export por jugador `Tarjeta amarilla` es el
      **minuto** de la tarjeta y `Tarjetas amarillas` el conteo. `CB_005` usaba el minuto
      (castigaba más una amarilla tardía). Corregido en `metricas_por_criterio.py` y
      regenerado el mapeo.
    - **Motor ~2× más rápido** (Wyscout 201 → 116 s) con resultado idéntico: criterios y
      perfiles celda a celda, indicadores con 0 diferencias numéricas. Una tabla al final
      en vez de una por grupo × indicador, y criterios y perfiles vectorizados.
    - **Export de liga entera de Wyscout** (`config/export_wyscout_liga.yaml`,
      `ingest/wyscout_liga.py`, carpeta `data/raw/wyscout_liga/`, nombre
      `wyscout_liga_<LIGA>_<temporada>_<corte>.xlsx`). Reconstruye los totales del export
      por jugador desde total, /90 × minutos o % × base. **Cada traducción está
      verificada con datos**: Serie A 2026, export con corte al 2026-05-23 (ese día 224
      jugadores tienen los mismos minutos en los dos formatos) frente a la suma de sus
      partidos; error relativo mediano ≤ 2 % y casi siempre ≈ 0. Rechazadas por no ser la
      misma métrica: "Posesión conquistada después de una entrada", "Jugadas claves",
      "Ataque en profundidad" y "Aceleraciones". En el pipeline, **si hay export de liga
      para una liga × temporada es la base** y el export por jugador de esa liga ×
      temporada no se suma (como el CSV de temporada de SICS); la carrera en otras
      competiciones sigue igual. La tabla maestra enlaza a sus jugadores por equipo y
      temporada, que el export trae dados.
    - **Los Excel de liga de Stalin NO están en `data/raw/`**: los de 2026 son de mayo y
      sustituirían a los de Diego, que llegan a octubre; y a la plantilla le faltan 16
      columnas, entre ellas despejes y balones perdidos/recuperados (pedidas). Cuando
      lleguen al día, se copian con la convención y se corre el pipeline.
    - **Documentos y Excel regenerados** el mismo día: `Calculo_del_score.md` (de dónde
      salen hoy los datos, hueco de grupo como §10.2, tres coberturas con `peso_grupo`),
      `doc_metricas_cuerpo.md` → `Metricas_nuevas_y_decisiones.md` para el gerente
      (estado sin JSON y qué criterios pesados esperan por ellos, "Despejes" = salidas
      del arquero, el error de las tarjetas, el export de liga y una tabla de datos que
      una liga no trae), `Flujo_del_sistema.md` (datos reales, ya no hay demo) y
      `Preguntas_club.txt` (ligas nuevas y dos preguntas de puesto). Los cinco Excel de
      `analysis/` regeneran con las mismas cifras de resumen; §4.9 estaba desfasado de
      antes (42/41 y 39 de 60 → **41/40 y 41 de 63**, tras la corrección de simetría de
      §4.14) y se corrige. `config/pesos_contexto.yaml`: alias de SICS de Uruguay,
      Colombia y Venezuela, alias real de Wyscout para Colombia (`Colombia. Liga
      BetPlay`) y las 12 ligas nuevas con factor vacío.
    - **Memoria del dashboard**: una vista con todas las pestañas pica en 1,1 GB y tarda
      ~5 s. Lo que agotó la memoria el 2026-10-25 fue un recorrido de cientos de vistas en
      un solo proceso de prueba, no el uso normal.

24. ~~**Wyscout de liga entera para las siete ligas (exports de Diego).**~~ **Hecho el
    2026-10-31.** Qué traen, en §2.

    - **Las siete ligas del alcance, un solo estándar**: los 15 archivos de
      `TorneoXTorneo` van a `data/raw/wyscout_liga/` y mandan en su liga × temporada
      (`2026`), también en Ecuador A, donde sustituyen a los 16 planteles por jugador
      (que siguen dando el resto de la carrera). Ojo: la temporada se rotula `2026`
      pero es una **ventana de 12 meses**.
    - **Trozos por edad** (`ingest/wyscout_liga.combinar`): se juntan, se quitan las
      filas idénticas (43) y los ids se rehacen sobre el conjunto. Un jugador que sale
      en dos ligas (un descendido) conserva su id.
    - **Pertenencia de cada equipo** (`pertenencia`, regla en
      `config/export_wyscout_liga.yaml`): un equipo es de una liga si suma ahí ≥ 40 %
      de los minutos del equipo mediano. Salen 16 equipos en Ecuador A (los mismos 16
      planteles), 12 en B, 16 en Uruguay, 20 en Colombia, 12 en Panamá y 14 en
      Venezuela. **Se excluyen 494 filas** de equipos que no son de ninguna liga
      cubierta: los que se fueron al exterior y los descendidos a una 2.ª que no
      tenemos (Envigado y Unión Magdalena; River Plate y Plaza Colonia; Chacaritas e
      Imbabura). Las filiales (`Aucas U20`) cuentan como su club. Correcciones a mano
      en `pertenencia.manual`. **Quien se fue a otra liga cubierta se queda** en el
      ranking de su liga anterior, con su club nuevo (decidido el 2026-10-31): el
      primer central de Ecuador A, J. Ontaneda, juega hoy en Águilas Doradas.
    - **Ascendidos y descendidos** (decisión del autor): sus filas se puntúan en la
      liga del archivo, pero llevan `liga_actual`, y al comparar entre ligas se les
      aplica **el factor de la liga en que juegan ahora** (`contexto.ajustar`,
      `ligas_actuales`): un descendido pesa menos, un ascendido más. Son 203 filas.
      Un descendido sale dos veces en el ranking entre ligas: con su tramo en A y
      con su tramo en B, los dos con el factor de B.
    - **Mínimo de 400' del export**: por debajo no hay métricas; esas 967 filas no se
      puntúan (se cuentan en el manifiesto). Con ellas en 0, los puntos medios
      bajaban a 26-41 en vez de 50.
    - **Puesto = 1.ª posición del export** (§3.1): 93 % de acierto frente al 82 %, y
      sin el sesgo hacia 2 altura (había 127 de 2 altura y 7 mediocentros en Ecuador A;
      ahora 54 y 26).
    - **Hueco de grupo por indicador en Wyscout** (§5.18, matiz del 2026-10-31).
    - Resultado: Ecuador A 381 evaluables, B 294, Uruguay 359, Colombia 480, Panamá
      400, Venezuela 327, **Argentina 2.ª 1.042** (36 equipos, añadida al alcance el
      mismo día); media 50 y cobertura 1 en todos los puestos. Cobertura por
      perfil: la de la columna "con las 16 columnas" menos `CB_006` / `FB_008`
      (central de área 70 %, arquero 84 %, lateral defensivo 55 %). 125 tests en
      verde.
    - **Documentos regenerados el 2026-11-01**: `Calculo_del_score.md` (fuente de
      Wyscout, puesto por 1.ª posición, pertenencia, hueco por indicador, peso de la
      liga actual), el documento del gerente (`doc_metricas_cuerpo.md` →
      `Metricas_nuevas_y_decisiones.md`: los criterios que quedan más débiles y el
      mínimo de 400'), `Flujo_del_sistema.md` e `Informe_plantel_Cato.xlsx`, donde la
      Cato de Wyscout sale ahora del export de liga (19 jugadores; 8 se quedan fuera
      por tener menos de 400'). **El mínimo de 400' es del export de Diego, no del
      sistema**: en Panamá y Argentina 2.ª el corte es 45'.

25. ~~**Componente de ML del TFM: autoencoder, métrica aprendida y red
    contrastiva.**~~ **Hecho el 2026-11-15.** Decisión y resultado en §5.20.

    - **Experimentos reproducibles**: `uv run --group ml python -m
      uc_scout.ml.experimento` (~2 h; `--rapido`, 1 semilla y solo Central, ~7 min)
      → `analysis/ML_resultados/` (`reconstruccion.csv`, `recuperacion.csv`,
      `resumen.md`). Protocolo: 5 pliegues **por jugador** (nunca el mismo jugador
      en entrenamiento y prueba) × 3 semillas. Wyscout: solo el export de liga.
    - **Módulos nuevos** en `src/uc_scout/ml/`: `indicadores.py` (matriz jugador ×
      indicador, por puesto o la unión de todos), `metrica.py` (pares y blanqueo),
      `recuperacion.py` (top-1, top-5, MRR), `redes.py` (autoencoder con máscara y
      red contrastiva residual) y `experimento.py`.
    - **Cifras medidas** (top-1, recuperar al mismo jugador en otro torneo, SICS, con
      el grupo de candidatos de un pliegue): crudo 28-38 % según el puesto, PCA 16
      y autoencoder 16 iguales o peores, métrica lineal **30-40 %**, red contrastiva
      igual que la lineal (±1, salvo Arquero: 38 contra 40). 3 altura es la excepción: con 38 indicadores y 460
      filas, nada le gana al crudo. Con la liga entera como candidatos, los
      indicadores recuperan el doble que los criterios (Central 10 % contra 6 %,
      Extremo 14 % contra 6 %). El top-1 depende del tamaño del grupo de
      candidatos: solo se comparan cifras medidas igual.
    - **Lo que se probó y no funcionó**, para la memoria: el autoencoder a 4 y a 16
      dimensiones pierde identidad frente al crudo; la red contrastiva v1 (lotes de
      ligas mezcladas, sin residual) quedaba por debajo del crudo; la v2 (lotes de
      una liga, residual sobre una métrica conjunta) ganaba a su punto de partida
      pero no a la métrica por puesto; la v3 (W por puesto y entrenable) empata.
    - **Dashboard**: "Parecidos" compara por indicadores por defecto, con la métrica
      aprendida si gana en validación cruzada (`similaridad.metrica_para`), y dice
      con qué cifra. Los criterios quedan como línea base, con la opción de ponderar
      por perfil.
    - En **Wyscout también hay pares**: temporadas del export por jugador (16
      planteles de Serie A y 3 de Argentina 2.ª). La métrica gana o pierde por 1-2
      puntos según el puesto, y el dashboard decide.
    - 12 tests nuevos (`tests/test_ml_metrica.py`); el de redes se salta si no está
      TensorFlow. **137 tests en verde.**

### 7.3 La prueba que decide si el mapeo sirve

15. **Calcular los criterios del plantel de la Cato y enseñárselos al cuerpo
    técnico.** Si los números no coinciden con lo que ya saben de sus propios
    jugadores, el mapeo está mal y hay que corregirlo **antes** de tocar el
    mercado. Ahora además tiene un segundo uso: es la sesión donde el gerente
    deportivo mueve métricas de un criterio a otro (§5.17), y donde se comprueba
    si los dos perfiles de un puesto ordenan distinto sobre jugadores que el cuerpo
    técnico conoce. Necesita exactamente los puntos 9 y 10.

    **Material listo el 2026-10-25:** `analysis/Informe_plantel_Cato.xlsx` (§7.2
    punto 23). Falta la sesión. Con los JSON se regenera con los 15 criterios de
    zona y secuencia que hoy no cuentan.

> **Para retomar (2026-11-15):** lo pendiente está en §7.1. El componente de ML está
> hecho y medido (§5.20, §7.2 punto 25); lo siguiente sin esperar a nadie es
> **redactarlo para la memoria** y concretar el módulo 6 (modelo e informes, §6). El pipeline completo se corre
> con `uv run python -m uc_scout.pipeline` (~6 min), los experimentos de ML con
> `uv run --group ml python -m uc_scout.ml.experimento` (~2 h) y los tests con
> `uv run pytest` (137 en verde).

---

## 8. Estructura del repositorio

**Estado real hoy (2026-10-25):** todo lo del árbol de abajo existe salvo
`ingest/api.py` y `notebooks/`. `data/raw/` tiene `sics/` (27 CSV de temporada),
`wyscout/` (19 planteles) y `_drive/`, la copia del Drive compartido, fuera de
git; `wyscout_liga/` se crea cuando llegue la re-exportación. Las descargas crudas
no se versionan. Las muestras se quedan en `data/` porque los
generadores de `analysis/` leen de ahí. `data/interim/` y `data/processed/` son
derivados y no se versionan. El
repositorio está bajo git desde el 2026-08-30, con copia privada en
`github.com/EioFlc14/uc_scout`.

```
uc_scout/
├── CLAUDE.md
├── data/                      insumos actuales (ver §2)
│   ├── raw/<proveedor>/       exports crudos, una carpeta por proveedor
│   ├── interim/               parseado y normalizado
│   └── processed/             jugador × criterio × score × proveedor × perfil
├── analysis/
│   ├── catalogo.py                      los 91 criterios, los 12 perfiles y sus
│   │                                    pesos (§3.2, §3.4)
│   ├── metricas_por_criterio.py         definición criterio → métricas (§4.8)
│   ├── gen_cobertura.py                 → Cobertura_Wyscout_vs_SICS.xlsx
│   ├── gen_metricas.py                  → Metricas_por_criterio.xlsx; valida
│   │                                      que toda métrica exista de verdad
│   ├── gen_comparacion.py               → Comparacion_mapeos.xlsx (§4.9)
│   ├── gen_config.py                    → config/*.yaml; verifica lo que emite
│   ├── gen_criterios_metricas.py        → UC_Criterios_y_Metricas_por_proveedor.xlsx
│   ├── gen_recetas.py                   → config/recetas_sics_json.yaml; calcula
│   │                                      el estado de cada receta contra el CSV
│   ├── gen_doc_metricas.py              → Metricas_nuevas_y_decisiones.md, desde
│   │                                      doc_metricas_cuerpo.md + config/
│   ├── gen_perfiles.py                  → Perfiles_y_cobertura.xlsx; verifica que
│   │                                      los 12 perfiles sumen 1.00
│   ├── gen_medicion_actual.py           → Medicion_actual_por_proveedor.xlsx: cómo se
│   │                                      mide HOY cada criterio (indicadores, columnas,
│   │                                      ligas con dato), para revisar con el club
│   ├── gen_agenda_club.py               → Agenda_reunion_club.xlsx: temas, decisiones y
│   │                                      material para la reunión con el club
│   ├── gen_validacion_posiciones.py     → Validacion_posiciones.xlsx: las posiciones
│   │                                      a validar, con ejemplos, para el club
│   ├── gen_informe_cato.py              → Informe_plantel_Cato.xlsx: el plantel
│   │                                      contra la Serie A, para el cuerpo técnico (§7.3)
│   ├── Cobertura_Wyscout_vs_SICS.xlsx   qué cubre cada fuente (§4.7)
│   ├── Metricas_por_criterio.xlsx       qué métricas miden cada criterio (§4.8)
│   ├── Comparacion_mapeos.xlsx          las dos opciones de mapeo, comparadas
│   ├── Perfiles_y_cobertura.xlsx        los 12 vectores de peso y qué parte de
│   │                                      cada perfil se puede medir (§4.10)
│   ├── Metricas_nuevas_y_decisiones.md  para el gerente deportivo: cómo se mide
│   │                                     cada criterio y las decisiones a revisar
│   │                                     (2026-10-04; el anexo es foto de config/)
│   └── UC_Criterios_y_Metricas_por_proveedor.xlsx
│                                         ENTREGABLE: criterio → métricas por
│                                         proveedor, sin pesos y sin relleno (§4.14)
├── config/
│   ├── criterios.yaml              91 criterios por puesto + peso por defecto
│   ├── perfiles.yaml               los 12 perfiles y su vector de pesos (§5.19)
│   ├── mapeo_<proveedor>.yaml      criterio → métricas, UNO POR PROVEEDOR (§5.1)
│   ├── diccionario_<proveedor>.yaml  nombre citado → columna real
│   ├── export_wyscout.yaml     pares de encabezado del export de Wyscout
│   ├── export_wyscout_liga.yaml  export de liga entera → columnas del export por jugador
│   ├── sics_csv_es.yaml        CSV de SICS en español → nombres en inglés
│   ├── puestos.yaml            código de posición → puesto del club (a validar)
│   ├── formaciones_sics.yaml   sistema + casilla del JSON → puesto (a validar)
│   ├── maestra_manual.yaml     correcciones manuales de la tabla maestra (y de Transfermarkt)
│   ├── transfermarkt.yaml      pausa, caché y reglas de enlace
│   ├── recetas_sics_json.yaml  JSON → columna del CSV, con estado verificado
│   ├── indicadores_<proveedor>.yaml  criterio → indicadores (SICS 73, Wyscout 55)
│   ├── derivadas_sics.yaml     métricas de zona, secuencia y ventana del JSON
│   ├── pesos_contexto.yaml         factores por liga y equipo
│   └── filtros.yaml                filtros a demanda (§5.9)
├── pyproject.toml             dependencias; entorno con `uv sync`
├── tests/                     aceptación contra las cifras verificadas
├── src/uc_scout/
│   ├── rutas.py               rutas del repo, en un solo sitio
│   ├── puestos.py             código de posición → puesto (hecho)
│   ├── maestra.py             tabla maestra SICS ↔ Wyscout (hecho)
│   ├── ingest/                interfaz única: (proveedor × medio)
│   │   ├── base.py            obtener(proveedor, partido/jugador) → crudo
│   │   ├── archivos.py        carpeta de descargas manuales — hoy, todo
│   │   ├── sics_json.py       JSON de eventing → Parquet (hecho)
│   │   ├── wyscout_xlsx.py    export "Player stats" → Parquet (hecho)
│   │   ├── wyscout_liga.py    export de liga entera de Wyscout (hecho)
│   │   ├── sics_csv.py        CSV por partido, desalineado corregido (hecho)
│   │   ├── transfermarkt.py   búsqueda y perfil, con pausa y caché (hecho)
│   │   └── api.py             cliente de API — cuando exista
│   ├── metrics/               métricas derivadas del eventing
│   │   ├── minutos.py         minutos jugados desde el JSON (hecho)
│   │   ├── recetas.py         aplica recetas JSON → columnas (hecho)
│   │   ├── derivadas.py       zona, secuencia y ventana desde el JSON (hecho)
│   │   └── tabla_sics.py      jugador × partido, JSON o CSV por columna (hecho)
│   ├── scoring/               criterio → score → ranking, por proveedor y perfil
│   │   ├── estadistica.py     shrinkage bayes empírico + percentil (hecho)
│   │   ├── contexto.py        ajuste por liga y equipo (hecho; faltan los factores)
│   │   └── motor.py           temporada → criterio → perfil (hecho)
│   ├── ml/                    componente de ML del TFM, opción B (§5.20)
│   │   ├── matriz.py          jugador × criterio, un proveedor y un puesto
│   │   ├── indicadores.py     jugador × indicador, por puesto o todos juntos
│   │   ├── metrica.py         pares "mismo jugador, otro torneo" + métrica lineal
│   │   ├── recuperacion.py    validación: ¿se encuentra a sí mismo?
│   │   ├── similaridad.py     parecidos a un jugador (por indicadores o criterios)
│   │   ├── arquetipos.py      clustering + validación (silueta, nula, ARI)
│   │   ├── redes.py           autoencoder y red contrastiva (Keras, grupo `ml`)
│   │   └── experimento.py     → analysis/ML_resultados/
│   ├── pipeline.py            data/raw → data/processed, en lote (hecho)
│   ├── mercado.py             enriquecimiento con Transfermarkt (hecho)
│   ├── demo.py                liga sintética para el dashboard (hecho)
│   └── app/                   dashboard Streamlit local (§5.13) (hecho)
│       ├── datos.py           lectura de processed/ y del catálogo
│       └── app.py             la interfaz
└── notebooks/
```

Stack: Python, pandas, Parquet + DuckDB. Streamlit local como entregable (§5.13).
Entorno gestionado con **uv**; `uv sync` creó el venv con **Python 3.12.13**, no
con el 3.14 del sistema (`requires-python >= 3.12`). Tests: `uv run pytest`.
PostgreSQL solo si aparece aplicación multiusuario.

### Convenciones

- Métricas normalizadas **por 90 minutos**, salvo porcentajes.
- **Sin umbral de minutos para entrar al análisis** (decidido el 2026-10-08): todo
  jugador con puesto y algún minuto se puntúa y forma parte de su grupo. El mínimo
  de minutos es un filtro del dashboard, a demanda; el shrinkage protege a quien
  jugó poco. Se puede reactivar con `umbral_minutos` en `config/filtros.yaml`.
- Scores de criterio en escala 0-100, comparables dentro de puesto y liga.
- Coordenadas: usar siempre `startPointNorm`/`endPointNorm`, cancha 105 × 68.
- Nombres de archivo crudo: `{proveedor}_{tipo}_{liga}_{temporada}_{id}.{ext}`.
  Export de liga de Wyscout: `data/raw/wyscout_liga/wyscout_liga_<LIGA>_<temporada>_<corte>.xlsx`,
  con `<LIGA>` una clave de `config/export_wyscout_liga.yaml` (`ECUADOR-SERIE-A`…).
  Los exports **no contienen su propia identidad** (jugador en Wyscout, equipo y
  partido en el CSV de SICS): el nombre del archivo es metadato, no decoración.
  En SICS, `tipo` es `json`, `csv` (por partido) o `temporada` (liga entera), y en
  la liga los espacios van como guiones: `sics_temporada_LIGAPRO-SERIE-A_2026_completa.csv`.
  La liga tiene que escribirse igual que la `competition` del JSON para que los dos
  se reconozcan como la misma. Wyscout: `data/raw/wyscout/<plantel>/Player stats <nombre>.xlsx`,
  una carpeta por plantel descargado.
- **Todo score lleva `proveedor`, `perfil` y `version_config`** como parte de su
  clave (§5.1, §5.17, §5.19). Dos scores del mismo jugador con proveedores
  distintos son dos filas, nunca un promedio. Lo mismo con dos perfiles: el
  ranking por defecto es un `perfil` más (`<puesto>_defecto`), no la ausencia de
  uno.
- `perfil_id` en **minúscula**, `criterio_id` en **mayúscula**. Así no colisionan
  ni se confunden al leer una clave.

---

## 9. Bitácora

| Fecha | Nota |
|---|---|
| 2026-12-05 | **Clic en el ranking elige al jugador** en «Ficha del jugador» y «Parecidos» (selección de fila de `st.dataframe`; solo cuando cambia la fila, para no pisar la elección a mano). |
| 2026-12-05 | **"Parecidos" según lo que importa al club** → §5.20. Una sola búsqueda: estadísticas ponderadas por el perfil del menú (peso del criterio repartido entre sus indicadores), con métrica aprendida diagonal, que conserva esos pesos (la completa los borraba). Sin selector indicadores/criterios; "Más coinciden en" dice estadística y criterio. 140 tests en verde. |
| 2026-12-05 | **Tabla maestra SICS ↔ Wyscout más fiable** (§4.6, `maestra.construir_por_temporada`). (1) **Edad**: si un candidato no cuadra con la edad del export de liga (> 1 año), se descarta; antes, 45 de 3.976 enlaces (1,1 %) tenían edad incompatible y casi todos eran errores (nombre y apellido cruzados, homónimos); ahora 0, y los conflictos bajan de 114 a 29. (2) **Apellido + edad con otra inicial** ("BOLANOS DENILSON" ↔ "J. Bolaños"): se enlaza solo si es el único candidato del equipo y ese jugador de SICS no tiene otro enlace; 41 enlaces, que cuadran en minutos igual que los de nombre (mediana 0,99). Enlazados: 83,5 % de los jugadores de SICS 2026 (88,8 % de los de 900'+; Serie A 92,6 %). Corregida la ficha "El mismo jugador en el otro proveedor": tomaba el enlace al export por plantel (sin datos de 2026) en vez del de liga, y decía que G. Valle no estaba. 139 tests en verde. |
| 2026-12-05 | **Experimentos de ML repetidos con los datos al 2026-12-04** → §5.20, `analysis/ML_resultados/`, `Memoria_ML.md`. 6.366 filas de SICS por torneo, 4.268 pares (antes ~3.100). El crudo mejora 2-5 puntos (más partidos por torneo); la métrica lineal gana en 4 de 7 puestos (antes 6); la red contrastiva queda ≈ 1 punto por encima de la lineal en 6 de 7 (antes empate); el autoencoder gana al imputar en 11 de 15 (antes 13). Conclusión ML frente a DL sin cambio de fondo. "Parecidos" usa la métrica en SICS en 4 de 7 puestos y en Wyscout en 3 de 8. |
| 2026-12-05 | **Valor de mercado y fin de contrato como filtros del dashboard** (§5.9). Salen del export de liga de Wyscout, que ya los traía y el pipeline descartaba; se guardan en `wyscout_jugadores.parquet`, también para los de < 400' (que no se puntúan en Wyscout pero sí en SICS). En SICS llegan por la tabla maestra: es dato de mercado, no una métrica (§5.2). Valor 0 de Wyscout = desconocido. Cobertura en un ranking típico: valor 30-60 %, contrato 50-80 %. Filtros: valor máximo (M€) y "contrato vence en ≤ 6/12/18/24 meses". Fuera el interruptor `UC_SCOUT_MERCADO`: valor y contrato se ven siempre que haya dato. Quitado el filtro de pie dominante (decisión del autor; §5.9 lo daba como principal). Quitada la columna Cobertura del ranking (≈100 % en todas las filas) y PJ cuando viene vacía; barra lateral compactada para que quepa sin scroll; el dashboard abre en Ecuador Serie A. Scores sin cambios. 137 tests en verde. |
| 2026-12-05 | **Datos actualizados (`CSV_Actualizado`)** → §2. SICS al día en las nueve ligas y con la Primera Nacional argentina de verdad (1.064 evaluables); Wyscout al 2026-12-04, un archivo por liga y aparentemente temporada 2026, pero aún con el mínimo de 400' (Panamá pasa de 45' a 400': 400 → 274 evaluables). El Wyscout de Argentina 2.ª llegó primero solo con 16-24 años y Diego lo resubió completo el mismo día (1.042 → 801 evaluables por el corte de 400'). Evaluables SICS en el alcance: 4.466; Wyscout 2026 en el alcance: 3.571. Cato en Wyscout: 21 (antes 19). 137 tests en verde. |
| 2026-11-15 | **Componente de ML del TFM decidido y medido** → §5.20, §7.2 punto 25. Con los contenidos de los módulos 4 (scikit-learn) y 5 (Keras) del máster, opción B. Señal autosupervisada: el mismo jugador en dos torneos de SICS. Resultados: el autoencoder empata con el PCA al reconstruir y le gana al deducir datos ocultos; para la similaridad, la métrica lineal aprendida de los pares gana al crudo y la red contrastiva empata con ella; no hay arquetipos claros. "Parecidos" pasa a comparar por indicadores (el doble de recuperación que por criterios), con la métrica si gana en validación. TensorFlow en el grupo opcional `ml`. 137 tests en verde. |
| 2026-11-03 | **§7.1 reescrita como lista de pendientes para retomar.** Revisados otra vez los CSV de SICS de Panamá y Argentina 2.ª (2026-11-02): siguen siendo los mismos archivos y siguen mal (Panamá, 2 equipos y ≤ 134'; "Argentina 2", la Clausura de Primera). Nuevo `analysis/gen_agenda_club.py` → `Agenda_reunion_club.xlsx`. |
| 2026-11-01 | **Factores de liga provisionales, archivo de medición actual y preguntas cerradas** → §6. Propuesta nuestra de factores para las siete ligas, marcada PROVISIONAL. Nuevo `analysis/gen_medicion_actual.py` → `Medicion_actual_por_proveedor.xlsx`: criterio → indicadores → columnas por proveedor y en cuántas ligas tiene dato hoy cada uno (SICS: 19 completos, 32 en parte de las ligas —casi todo por Bolivia Clausura—, 13 sin dato por falta de JSON, 9 del 2 altura sin puesto; Wyscout: 23 completos, 30 con menos indicadores, 2 sin dato). Cerradas: `Extremo profundo` se ofrece, no hay SkillCorner, ni jugadores de referencia, ni licencia, ni EA FC, ni preguntas a SICS; manda el archivo de criterios tal como está (`WG_004` fuera); **SICS solo con el CSV, sin esperar los JSON**. Nuevo `gen_validacion_posiciones.py` → `Validacion_posiciones.xlsx`. |
| 2026-10-31 | **Wyscout de liga entera para las siete ligas** → §2, §3.1, §5.18, §7.2 punto 24. Los exports de Diego (`TorneoXTorneo`) pasan a ser la base de Wyscout en Ecuador A y B, Uruguay, Colombia, Panamá, Venezuela y Argentina 2.ª (que se suma al alcance de §1), aunque cubren 12 meses y no traen las 16 columnas (decisión del autor). En Wyscout, una columna que falta en toda la liga quita solo sus indicadores, no el criterio. Pertenencia de equipos por minutos: fuera los que se fueron a ligas no cubiertas, y ascendidos y descendidos con el factor de su liga actual. Hallados el mínimo de 400' del export y el sesgo de puesto hacia 2 altura; corregidos. Tabla de posiciones Wyscout → puesto del club en §3.1. 125 tests en verde. |
| 2026-10-25 | **Documentos al día** → §7.2 punto 23. Regenerados `Calculo_del_score.md`, el documento del gerente (`Metricas_nuevas_y_decisiones.md`), `Flujo_del_sistema.md`, `Preguntas_club.txt` y los cinco Excel de `analysis/`. Alias de SICS para Uruguay, Colombia y Venezuela y las 12 ligas nuevas en `pesos_contexto.yaml`, sin factor. Corregidas cifras de §4.9 que venían desfasadas desde septiembre. |
| 2026-10-25 | **Informe del plantel, hueco de grupo y export de liga de Wyscout** → §5.18, §7.2 punto 23. Informe de la Cato para el cuerpo técnico (`Informe_plantel_Cato.xlsx`). Los criterios sin dato en todo un grupo se reparten como lo no medible (decisión del autor): antes los puntos de SICS se hundían en proporción a lo que falta sin JSON. Corregido `CB_005` de Wyscout, que usaba el minuto de la amarilla en vez del conteo. Motor ~2× más rápido, mismo resultado. Parser del export de liga de Wyscout con cada columna verificada contra el export por jugador; sus archivos esperan la re-exportación de Stalin. 122 tests en verde. |
| 2026-10-25 | **Segunda descarga del Drive** → §2, §7.2 punto 22. SICS de 14 países (26 CSV nuevos, en español: diccionario ES→EN en `config/sics_csv_es.yaml`; `Despejes` resulta ser `Claims`), los 16 planteles de Serie A y 3 de Argentina 2.ª en Wyscout, y sin integrar los Excel de liga entera de Wyscout y EA FC (§6). Corregidos: delantero sin posición detallada, partido sin marcador, archivos `undefined` y de plantilla de arquero, homónimos numerados, dos apellidos frente a uno. Tabla maestra ~10× más rápida con resultado idéntico. 7.814 evaluables en SICS. Faltan SICS de México, Brasil 1.ª y Argentina 2.ª. 117 tests en verde. |
| 2026-10-12 | **Primeros datos reales de liga** → §2, §7.2 punto 21. CSV de temporada de SICS (Ecuador A y B, Argentina Apertura y Clausura) y 117 exports de Wyscout de 4 planteles, en `data/raw/`. Parser del CSV de temporada (columnas alineadas, clave nombre + año, traspasos con fila vacía), pipeline que acepta a la vez CSV de temporada, JSON + CSV por partido y Wyscout (la temporada manda; el JSON solo añade derivadas si cubre ≥ 95 % de los minutos), Wyscout por carpeta de plantel con id único (hay dos "B. Carabalí"), y tabla maestra por equipo + temporada: 97 + 1 manual de 117. Hallazgos: SICS omite a F. Martínez también en el CSV de temporada; `Goals Provoked` vacía en Serie A y Argentina; no hay `2 altura` en SICS. 1.669 evaluables en SICS. La matriz del ML quita los criterios sin dato en todo el puesto: sin eso, "Parecidos" se caía en Lateral y Extremo. 114 tests en verde. |
| 2026-10-08 | **Sin umbral de minutos**: todos los jugadores con minutos entran al análisis; el mínimo es un filtro del dashboard (§8 Convenciones). Con 600 fijos, el ranking quedaba vacío las primeras 6-7 jornadas. El motor ahora respeta `umbral_minutos.activo`, que antes ignoraba. La demo pasa de 203 a 240 evaluables. |
| 2026-10-08 | **Un peso por liga, igual para todos los puestos** → §7.2 punto 20. Confirmado el diseño de `config/pesos_contexto.yaml`: un factor por liga (más uno opcional por equipo), sin desglose por puesto. Para la demo a gerencia, el dashboard muestra solo el ranking y sin datos de mercado (`UC_SCOUT_PESTANAS=todas` y `UC_SCOUT_MERCADO=1` los recuperan), con el score en número además de la barra. Nuevos `analysis/Flujo_del_sistema.md` (para gerencia) y `analysis/Calculo_del_score.md` (el cálculo de punta a punta). |
| 2026-10-04 | **Derivadas 19× más rápidas, documento regenerable y ajuste por liga y equipo** → §7.2 punto 20. Vectorización con resultado idéntico. El documento del gerente se regenera desde `config/`. Mecanismo completo de factores por liga y equipo, con alias por proveedor y comparación entre ligas en el dashboard; solo faltan los números del club. `pesos_contexto.yaml` pasa a editarse a mano. 93 tests en verde. |
| 2026-10-04 | **Descartado el filtro negativo con proxies** → §5.16. Los proxies del club para criterios sin dato no entran ni como puntaje ni como alerta: una bandera junto al jugador se lee como castigo. |
| 2026-10-04 | **Transfermarkt y filtro de costo** → §7.2 punto 19. Cliente con pausa de 6 s y caché de 30 días; `robots.txt` lo permite. Enlace por apellido + inicial + año de nacimiento, con `conflicto` si hay varios y correcciones manuales. Probado en vivo con 3 jugadores de la Cato, los 3 enlazados. Dashboard con filtro de costo, valor, contrato y cesión. 85 tests en verde. |
| 2026-10-04 | **Puesto por sistema + casilla del JSON, proveedores lado a lado y trazabilidad** → §7.2 punto 18. El JSON trae el sistema y la casilla de cada titular; con 16 sistemas en `config/formaciones_sics.yaml` (todos `a_validar`), el puesto **coincide con el CSV en 12 de 12** y los suplentes heredan la casilla del reemplazado. Los rivales ya se pueden puntuar: 31 evaluables en la muestra en vez de 12. La opción D de §5.20 queda resuelta por regla, sin ML. Tabla maestra en el pipeline y comparación SICS/Wyscout en la ficha, sin promediar. Tabla por partido para llegar de un score a sus partidos. 78 tests en verde. |
| 2026-10-04 | **Línea base del componente de ML, opción B** → §5.20, §7.2 punto 17. Matriz jugador × criterio por proveedor y puesto, similaridad coseno (ponderable por perfil) y arquetipos por PCA + k-means sobre la forma del perfil. Tres hallazgos de método, cada uno con su test: sin quitar el nivel, el clustering separa buenos de flojos; los criterios idénticos (Wyscout `FB_001` = `FB_004`) pesan doble; y un eje continuo se corta en dos de forma estable, por lo que hace falta una referencia nula. En la demo no hay arquetipos fiables, como corresponde. Pestaña "Parecidos" en el dashboard. 73 tests en verde. |
| 2026-10-04 | **Pipeline en lote, liga sintética y dashboard Streamlit** → §7.2 punto 16. El dashboard solo lee `data/processed/`; la demo pasa por el mismo motor y va marcada como sintética en todas partes. `uv` instala Streamlit por defecto (grupo `app`). 64 tests en verde. |
| 2026-10-04 | **Tanda 2: métricas derivadas del JSON y SICS completo** → §4.1, §7.2 punto 14. 28 métricas de zona, secuencia y ventana para los 15 criterios que faltaban; cada una implementa un `deriv:` del mapeo, y un test lo exige. Halladas cuatro convenciones del dato: el clip está centrado en la acción (instante = mitad del clip), `Killer Pass`/`Side Balls`/`Assist`/`One-Two` anotan un `Pass` existente, `Pressure` es una fase del equipo que presiona, e `id_grupo` no es la posesión. Nuevo tipo `cociente`. Las derivadas son propuesta sin validar. 59 tests en verde. |
| 2026-10-04 | **Tanda 1 de los criterios restantes** → §7.2, punto 14. Wyscout completo (55 de 55 medibles); SICS 58 de 73, y los 15 que faltan esperan métricas derivadas del JSON (tanda 2). 12 recetas nuevas; el motor de recetas acepta `espejo` y `sin_tags`. Hallado que un `Shot Against` bloqueado va al defensor que bloquea. `Aggression Index` y los `Set Pieces Conceded` quedan fuera, documentado en `no_usadas`. 43 tests en verde. |
| 2026-10-02 | **El peso huérfano se renormaliza** → §4.13, §5.18. Sustituye la regla provisional de no renormalizar. Lo que cada proveedor no mide se conoce de antemano por su mapeo: esos criterios salen del vector y su peso se reparte en proporción entre los medibles, por perfil y por proveedor, aceptando que desfavorezca a algún perfil (`Extremo profundo` pierde velocidad, 23 %). El defecto pasa a ser la media de los vectores ya ajustados, para que siga siendo la media de los scores de perfil. Un dato que falta en un jugador concreto no se renormaliza: baja su `cobertura`. El motor añade `peso_medible`. 43 tests en verde. |
| 2026-09-27 | **Indicadores de los 21 criterios del bloque 1 y motor de scoring de punta a punta** → §7.2, punto 14. 47 recetas JSON verificadas contra el CSV, 16 coherentes, 0 fallidas; los `Touches…` no se reproducen desde el JSON. `Shot Quality` resulta ser `xGOT − xG`. El CSV de J24 es solo de la Cato: sin CSV no hay puesto en SICS, lo que refuerza la opción D de §5.20. Indicadores atados por test al mapeo de cada criterio; salen dos asimetrías del mapeo (`DM_005` SICS, `DM_003` Wyscout). Motor probado con caso sintético y sobre las muestras; no validado, con un partido no se puede. 41 tests en verde. |
| 2026-09-27 | **Puestos, tabla maestra y motor estadístico** → §7.2, puntos 10c y 13. `config/puestos.yaml` traduce códigos de Wyscout y del CSV de SICS a los 8 puestos, con 11 correspondencias `a_validar`. Parser del CSV de SICS con el desalineado corregido. Tabla maestra SICS ↔ Wyscout por partido + equipo + apellido + inicial: enlaza a Londoño y no enlaza homónimos. Shrinkage Beta-Binomial / Gamma-Poisson y percentil, verificados por simulación. 28 tests en verde. |
| 2026-09-27 | **Confirmados** el percentil como escala común y el desdoble volumen/90 + % de cada par → §5.21. **Supuesto de trabajo: sin límite de descarga**; los límites de §6 no condicionan el diseño por ahora. |
| 2026-09-27 | **Decidida la cadena dato → score** → §5.21: agregación de temporada como suma de sumas, indicadores equiponderados dentro de cada criterio, shrinkage por bayes empírico (Beta-Binomial para %, Gamma-Poisson para conteos por 90, prior estimado del grupo) y regla de enlace de la tabla maestra. Quedan como propuesta el percentil como escala común, el desdoble volumen/90 + % de cada par, y la asignación de puesto por código de posición con tabla validada por el club. |
| 2026-09-27 | **Minutos jugados y parser de Wyscout** → §7.2, punto 10b. Los minutos calculados solo con el JSON **reproducen exacto el `Play Time` del CSV** en los 12 jugadores; eso **descarta que el CSV filtre por minutos** (§6): falta un titular de 75 min y está uno de 51. El parser de Wyscout pasa §4.3 y §4.4 y encuentra las métricas del mapeo en el export. `gen_config.py` emite `config/export_wyscout.yaml` con los 21 pares de encabezado y comprueba que coincidan con el export; versión de `config/` → 2026-09-27, sin cambios de contenido en los otros ocho YAML. Hallado: el marcador de Wyscout puede llevar sufijo `(P)` / `(E)`, sin significado documentado. |
| 2026-09-27 | **Arranca la implementación: fases 0 y 1.** `pyproject.toml` + uv, paquete `src/uc_scout/`, interfaz de ingesta proveedor × medio (§5.8) y **parser del JSON de SICS → Parquet** (§7.2, punto 10). Aceptación en verde: **reproduce exactamente el CSV** en 5 métricas + recuperaciones para los 12 jugadores, y todas las cifras de §4.1 salvo una. **Corregida §4.1**: norm = raw son **1.517** y espejo **1.354**, no 1.520 / 1.351; la cifra anterior no se pudo reproducir, y la nueva cuadra exacta con `attackingDirection`. Registrado lo que la auditoría no tenía: los `… Against` van con el **equipo que defiende** (y `Shot Against` con su arquero); existen `result` e `intersectionPoint` (con altura del tiro); y `Player In`/`Out` y `Red Card` permiten calcular minutos. |
| 2026-09-27 | **Documentadas las opciones de IA del TFM** → §5.20: A valor de la acción (red neuronal, supervisada), B embeddings + similaridad + arquetipos, C xG propio, D clasificador de puesto; y lo descartado por el diseño (nota del ojeador, traducción entre proveedores, criterios sin dato, autoría de presiones). Preferencia por B, sin decidir. |
| 2026-09-27 | **El entregable pasa a ser un dashboard en Streamlit local, no un PDF** → §5.13, §8. **El proyecto es un TFM de IA aplicada al deporte**: el componente de ML o redes neuronales es requisito y lo central del trabajo; cuál es queda abierto → §1, §6. |
| 2026-09-20 | **Segunda descarga del Excel de perfiles: no cambia nada del contenido.** Comparadas las dos versiones celda por celda en las cinco hojas: **una sola diferencia**, y es un rótulo —`1.Criterios!E21`, la etiqueta `TOTAL` de la columna del Mediocentro, sustituida por tres espacios; la fórmula de suma de al lado sigue intacta—. Los 91 criterios, los 12 perfiles y los 12 vectores de peso son idénticos, y al regenerar sale lo mismo: los cinco Excel de `analysis/` **sin una sola celda distinta** y los ocho YAML de `config/` **byte a byte iguales** (verificado). Lo único accionable: ese rótulo borrado **rompía la verificación de `gen_config.py`**, que cerraba cada bloque de perfiles al ver `TOTAL` en su propia columna y sin él seguía leyendo hasta el bloque siguiente. Corregido — la fila de cierre se busca sobre la fila entera y una celda con solo espacios cuenta como vacía—, y comprobado que el guardia sigue fallando si `catalogo.py` se desincroniza del Excel. El archivo de `data/` se reemplaza por esta segunda descarga → §2, §3.4. |
| 2026-09-20 | **`SUPER DESTACADAS` queda descartada** → §4.11. El club confirma que no se va a completar y que **la priorización se expresa solo en los pesos por criterio**. Sale de las preguntas abiertas (§6) y de los pasos pendientes (§7.1), donde llevaba desde el 2026-08-30. Razón de fondo: un criterio al 25 % ya dice dónde mirar, y marcar además qué métricas dentro de él importan sería priorizar dos veces sobre lo mismo en dos idiomas distintos — con perfiles todavía más, porque el mismo criterio pesa 3 % en uno y 17 % en otro y eso ya captura el matiz. Consecuencia: **el modelo de cada proveedor usa todas las métricas que el mapeo asigna a cada criterio**; podar la lista, si hace falta, sale de la revisión con el gerente deportivo (§5.17), no de una columna del Excel. |
| 2026-09-20 | **Perfiles por puesto: el club entrega `260825_TFM_UC_Criterios&Metricas+Perfiles.xlsx`** → §3.4. Cada puesto pasa a tener uno o más perfiles, y un perfil es **un vector de pesos sobre los mismos criterios**: verificado que los 12 perfiles usan exactamente los criterios de su puesto, con el mismo texto y orden, sin duplicados ni faltantes, y que **los 12 suman 1.00**. El catálogo sigue en 91 criterios y las hojas `2.Metricas_*` son idénticas byte a byte a las anteriores. Cuatro puestos ganan un segundo perfil (Central, Lateral, Extremo, Delantero) y **los otros cuatro tienen uno solo de forma definitiva**, no pendiente. El hallazgo que obliga a reescribir §3.2, §4.10 y §4.13: **el primer perfil NO es la ponderación anterior**, el club la reescribió en esos cuatro puestos (`CB_005` 27 → 7 %, `WG_014` 15 → 7 %, `ST_003` 10 → 3 %…), así que la ponderación del 2026-08-30 **queda sustituida entera** y ya no describe a nada. Arquero, Mediocentro, 2 altura y 3 altura conservan pesos idénticos. Decidido: ranking por defecto = **media simple de los perfiles**, más "Ordenar por perfil X" → §5.19; y el peso huérfano se sigue **sin renormalizar**, ahora por perfil → §5.18. `analysis/catalogo.py` pasa de `PESOS` a `PERFILES` con `PESOS` derivado; nuevo `config/perfiles.yaml`; `gen_config.py` **relee el Excel y falla si `catalogo.py` se desincroniza** —comprobado provocando el fallo—. Nuevo `analysis/gen_perfiles.py` → `Perfiles_y_cobertura.xlsx`. Los cuatro Excel anteriores regeneran sin un número distinto: el catálogo no cambió. |
| 2026-09-20 | **La cobertura ponderada pasa a ser por perfil** → §4.10, §4.13. Dos perfiles del mismo puesto tienen cobertura distinta porque el criterio sin dato pesa distinto en cada uno. **`Extremo profundo` deja el 55 % de su peso sin medir** (era 42 % el puesto entero), porque el club subió `WG_014` velocidad de 15 % a 23 % y `WG_002` jugar en el sitio de 5 % a 10 % — los dos sin dato. Y medido: **la distinción entre los dos extremos no sobrevive a los datos**, la distancia entre sus vectores cae del 23 % al 16 % al quitar lo que no se mide, mientras que en Central (35 → 37 %), Delantero (24 → 25 %) y Lateral (17 → 22 %) aguanta o se acentúa. Es decir, el club define "extremo profundo" justo por lo que ninguna fuente de eventos puede medir: renormalizar ahí borraría el criterio que define el perfil y devolvería casi el ranking del otro extremo. Nueva pregunta bloqueante en §6: **¿se ofrece `Extremo profundo` como perfil?** |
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
