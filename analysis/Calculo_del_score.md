# Cómo se calcula el score — de principio a fin

*UC Scout · octubre 2026, actualizado el 1 de noviembre. Describe lo que hace hoy
el sistema (`src/uc_scout/scoring/`), con los pesos y parámetros de `config/`.*

---

## Resumen en una línea

> **El score de un jugador es la media ponderada, con los pesos del club, de
> sus notas por criterio. Cada nota de criterio es su posición (0-100) frente a
> los jugadores de su mismo puesto, liga y temporada, medida con los datos de un
> solo proveedor.**

La cadena completa:

```
 PARTIDOS ──▶ PUESTO ──▶ TEMPORADA ──▶ GRUPO DE ──▶ INDICADORES ──▶ CORRECCIÓN POR
 (un solo     del         (suma de      COMPARACIÓN  (por 90 y        POCA MUESTRA
 proveedor)   jugador     partidos)     liga×temp×   % de acierto)    (shrinkage)
                                        puesto                             │
                                                                           ▼
 AJUSTE ENTRE ◀── SCORE DEL ◀── PESOS DEL PERFIL ◀── NOTA DEL ◀──── PERCENTIL
 LIGAS            PERFIL        (renormalizados a     CRITERIO        0-100
 (opcional)       0-100         lo que tiene dato)    (media)         en el grupo
```

Hay **cuatro piezas** que definen el resultado, y cada una vive en un archivo
editable:

| Pieza | Quién la decide | Dónde vive |
|---|---|---|
| Criterios de cada puesto (91) | El club | `config/criterios.yaml` |
| Perfiles y sus pesos (12) | El club | `config/perfiles.yaml` |
| Qué estadísticas miden cada criterio, por proveedor | Nosotros, revisable con el gerente deportivo | `config/mapeo_<proveedor>.yaml` e `config/indicadores_<proveedor>.yaml` |
| Peso de cada liga (y, opcional, de cada equipo) | El club (pendiente) | `config/pesos_contexto.yaml` |

---

## 1. Los ingredientes

### 1.1 Criterios, puestos y perfiles (del club)

- **8 puestos**: Arquero, Lateral, Central, Mediocentro, 2 altura, 3 altura,
  Extremo, Delantero.
- **91 criterios** repartidos entre ellos (de 7 a 16 por puesto). Ejemplo,
  Central: *Defensa de área*, *Juego aéreo*, *Duelo en la posición*, *Salida de
  balón*…
- **12 perfiles.** Un perfil es un **reparto de 100 puntos de importancia**
  entre los criterios del puesto. Mismos criterios, distinto reparto:

| Puesto | Perfiles |
|---|---|
| Central | Central de área · Central de espacios |
| Lateral | Lateral defensivo · Lateral ofensivo |
| Extremo | Extremo de juego · Extremo profundo |
| Delantero | Delantero de posición · Delantero de movilidad |
| Arquero, Mediocentro, 2 altura, 3 altura | un solo perfil cada uno |

Además, cada puesto tiene un **perfil por defecto** (`<puesto>_defecto`), que
es la **media simple** de sus perfiles. Es lo que se ve si no se elige perfil.

### 1.2 Proveedores de datos

Hoy hay dos: **SICS** y **Wyscout**. El diseño admite más (SkillCorner, Opta)
sin tocar el cálculo: basta con un mapeo y unos indicadores nuevos.

> **Regla de oro: un proveedor, un score.** Cada proveedor tiene su propio
> cálculo completo, de punta a punta. **Nunca se mezclan, nunca se promedian y
> nunca se convierte el score de uno al otro.**
>
> La razón es concreta: el mismo jugador, en el mismo partido, tiene **4 regates
> en Wyscout y 0 en SICS**, y **11 duelos contra 4**. Cada proveedor cuenta a su
> manera. Mezclarlos premiaría o castigaría al jugador según quién lo midió, no
> según cómo jugó.
>
> Por eso el dashboard pide elegir proveedor, y un mismo jugador puede tener dos
> scores distintos, uno por proveedor, que nunca se suman ni se promedian.

### 1.3 Mapeo criterio → estadísticas (por proveedor)

Para cada criterio y cada proveedor, el mapeo dice **qué estadísticas de ese
proveedor lo reflejan** y con qué fidelidad:

| Fidelidad | Significado | ¿Entra en el score? |
|---|---|---|
| **mide** | Las estadísticas capturan el criterio | Sí |
| **aproxima** | Lo reflejan en parte (un proxy razonable) | Sí, con el mismo trato que *mide* (pregunta abierta al club: ¿debería pesar menos?) |
| **no mide** | Ningún dato del proveedor lo captura | **No**: sale del cálculo (ver sección 10.1) |

Ejemplo: *Coordinación con su línea* (central) es **no mide** en los dos
proveedores. Un central bien coordinado no genera ninguna acción registrada; haría
falta tracking.

---

## 2. Paso 1 · Los datos de cada partido

Por cada jugador se obtienen sus estadísticas —pases, pases precisos, duelos,
duelos ganados, tiros, recuperaciones, xG, etc.— y sus **minutos jugados**, por
partido o ya sumadas por temporada, según lo que entregue el proveedor.

| Proveedor | De dónde salen |
|---|---|
| **SICS** | Hoy, del **CSV de temporada de la liga entera**: una fila por jugador con sus totales. Hay 27 ligas y temporadas de 14 países; las de fuera de Ecuador y Argentina vienen con la interfaz en español y se traducen al leer. Cuando lleguen los **archivos de eventos (JSON)** de cada partido, aportan **28 métricas propias** calculadas con las coordenadas y la secuencia de las acciones (p. ej. *acciones defensivas dentro del área propia*, *recepciones entre líneas*); el JSON reproduce exactamente las planillas de SICS. |
| **Wyscout** | Hoy, del **export de liga entera** de las siete ligas del alcance (Ecuador A y B, Uruguay, Colombia, Panamá, Venezuela y Argentina 2.ª): una fila por jugador con totales, valores por 90 y porcentajes, de los que se reconstruyen los totales. El **export por jugador** (una fila por partido) aporta el resto de la carrera de cada jugador: copas y otras ligas. Ninguno de los dos trae coordenadas: no se pueden calcular métricas por zona. |

> **Hoy faltan los JSON de SICS.** Mientras no estén, los 15 criterios que se miden
> con esas 28 métricas quedan sin dato para todos (ver paso 9, sección 10.2).

> **Tres rasgos del export de liga de Wyscout que conviene tener presentes:**
>
> - **Cubre los últimos 12 meses**, no la temporada: de finales de octubre de 2025 a
>   finales de octubre de 2026. Se rotula como temporada 2026.
> - **Le faltan 16 columnas** que usan los indicadores (despejes, balones perdidos y
>   recuperados, entradas logradas, acciones, asistencias a tiro, saques de meta…).
>   Se quitan solo los indicadores que las usan (sección 9).
> - **Por debajo de 400 minutos** (45 en Panamá y Argentina 2.ª), Wyscout no
>   entrega ninguna métrica: esos jugadores no se puntúan.

---

## 3. Paso 2 · El puesto del jugador

El puesto decide **contra quién se compara** el jugador y **qué criterios se le
aplican**.

- **Por partido**: se traduce el código de posición del proveedor a uno de los 8
  puestos del club (`config/puestos.yaml`). En SICS, si el CSV no trae al jugador,
  el puesto sale del sistema táctico del equipo y la casilla que ocupa en el JSON
  (`config/formaciones_sics.yaml`).
- **En la temporada**: el puesto es **aquel en el que jugó más minutos**.
- **En el export de liga de Wyscout**, que trae una sola fila por jugador con hasta
  tres posiciones, **manda la primera**: es su posición principal. Coincide con el
  puesto de más minutos en el 93 % de 331 jugadores de la Serie A.

La tabla completa de qué posición de cada proveedor va a cada puesto del club está
en `CLAUDE.md`, §3.1.

> Pendiente de validar con el club: algunas traducciones no son obvias (¿el doble
> pivote es Mediocentro o 2 altura? ¿Los carrileros son Lateral o Extremo?).

---

## 4. Paso 3 · Sumar la temporada

Se suman todos los partidos de la temporada **por jugador, liga y temporada**.

- **Suma de sumas, no media de partidos.** El % de pase de la temporada es
  `total de pases precisos / total de pases`, no la media de los % de cada
  partido. Así, un partido de 3 pases no pesa lo mismo que uno de 60.
- **Un dato faltante en un partido anula esa estadística en la temporada.** Un
  total al que le faltan partidos engaña, así que se prefiere no tenerlo.

---

## 5. Paso 4 · Quién entra y contra quién se compara

- **Entran todos los jugadores**: basta con tener puesto y haber jugado algún
  minuto. **No hay un mínimo de minutos para entrar al análisis** (decidido el
  2026-10-08). Así el sistema funciona desde la primera jornada.
- **El mínimo de minutos es un filtro del dashboard**, que cada usuario mueve a
  demanda ("Minutos mínimos", en la barra lateral). Ocultar a alguien de la lista
  **no cambia** el score de los demás.
- A quien jugó poco lo protege la **corrección por poca muestra** (paso 6): con
  pocos minutos, su dato se acerca a la media del grupo y no puede aparecer arriba
  del ranking por un buen partido suelto.
- **Grupo de comparación = misma liga × misma temporada × mismo puesto**, dentro
  del mismo proveedor.
- **En el export de liga de Wyscout, solo cuentan los equipos de la liga.** Como
  cubre 12 meses, trae también a jugadores que ya se fueron, con su club actual. Un
  equipo es de una liga si suma ahí al menos el 40 % de los minutos de un equipo
  típico de esa liga. Si el club actual no es de ninguna liga cubierta (se fue al
  exterior, o descendió a una 2.ª que no tenemos), el jugador se excluye. Si se fue
  a otra liga cubierta, se queda en el ranking de su liga anterior con su club nuevo.
  Ascendidos y descendidos se quedan, y al comparar entre ligas llevan el peso de la
  liga en la que juegan ahora (sección 12).

> El grupo es el **puesto**, no el perfil. Un central se compara con todos los
> centrales, no solo con "los centrales de área": nadie ha etiquetado a los
> jugadores por perfil. **El perfil dice qué se premia, no contra quién se
> mide.**

---

## 6. Paso 5 · De estadísticas a indicadores

Una estadística cruda no se compara directamente. Se convierte en
**indicadores**, de estos tipos (`config/indicadores_<proveedor>.yaml`):

| Tipo | Cálculo | Ejemplo |
|---|---|---|
| **Por 90** | total / minutos × 90 | Duelos defensivos por 90 |
| **Porcentaje** | éxitos / intentos | % de duelos defensivos ganados |
| **Cociente** | una razón que no es tasa de éxito | Segundos de posesión por recepción |
| **Diferencia por 90** | (A − B) / minutos × 90 | Pases cortos = pases − pases largos |

Dos reglas:

1. **Cada par total/éxito da dos indicadores: volumen y acierto.** "Pases" y
   "pases precisos" generan *pases por 90* y *% de pase*. Así el porcentaje no
   esconde el volumen: un 95 % de acierto con 10 pases por partido no es lo mismo
   que con 60.
2. **Sentido.** En la mayoría, *más es mejor*. En algunos, *menos es mejor*
   (pérdidas en campo propio, veces que lo regatean), y se invierten. Unos pocos
   son de **estilo** (p. ej. si el arquero saca corto o largo): se muestran pero
   **no puntúan**, porque ninguna de las dos opciones es mejor en sí misma.

**Ejemplo real · `CB_004` Duelo en la posición (Central), con SICS:**

| Indicador | Tipo | Sentido |
|---|---|---|
| Duelos defensivos por 90 | por 90 | más es mejor |
| % de duelos defensivos ganados | porcentaje | más es mejor |
| Entradas por 90 | por 90 | más es mejor |
| % de entradas ganadas | porcentaje | más es mejor |
| Veces superado por regate por 90 | por 90 | **menos es mejor** |
| Recuperaciones por 90 | por 90 | más es mejor |

Con Wyscout el mismo criterio usa las columnas de Wyscout (duelos defensivos,
entradas a ras de suelo, interceptaciones, balones recuperados): **mismo
criterio, otras estadísticas**. En el export de liga de Wyscout no vienen ni las
entradas logradas ni los balones recuperados, así que `CB_004` se mide con cuatro
indicadores: duelos defensivos por 90, su %, entradas por 90 e interceptaciones
por 90.

---

## 7. Paso 6 · Corrección por poca muestra (shrinkage)

**Problema:** un central que ganó 6 de 8 duelos tiene un 75 %, y uno que ganó 90
de 140 tiene un 64 %. ¿Es mejor el primero? Con 8 duelos, el 75 % puede ser
pura suerte.

**Solución:** a cada jugador se le suman unos **intentos "virtuales"** con la
media de su grupo. Con pocos intentos manda la media del grupo; con muchos, manda
su propio dato.

> **Ejemplo ilustrativo.** Media del grupo: 60 % de duelos ganados. Fuerza de la
> corrección: 20 duelos virtuales.
>
> - Jugador A, 6 de 8: (6 + 0,60 × 20) / (8 + 20) = 18 / 28 = **64 %** (baja desde 75 %)
> - Jugador B, 90 de 140: (90 + 12) / (140 + 20) = 102 / 160 = **64 %** (casi no se mueve)
>
> Con la corrección, los dos quedan a la par: A todavía no ha demostrado ser mejor.

- **Porcentajes** → modelo Beta-Binomial (lo del ejemplo).
- **Conteos por 90** → modelo Gamma-Poisson: lo mismo, con **minutos virtuales**
  a la media del grupo. Un jugador con 2 goles en 200 minutos no aparece como
  "0,9 goles por 90".
- **La fuerza de la corrección no se elige a mano**: se estima de cada grupo,
  según cuánto varían de verdad los jugadores una vez descontado el azar.
- **Es la protección principal contra la casualidad.** Como no hay un mínimo de
  minutos para entrar al análisis (paso 4), un jugador con pocos minutos sí
  recibe score, pero su dato queda cerca de la media del grupo hasta que juegue
  más. No puede aparecer arriba del ranking por un buen partido suelto.
- **Sin corrección**: las métricas de modelo (xG, xT, xA…), porque no son
  conteos y algunas pueden ser negativas, y los cocientes. *Método pendiente de
  decidir.*

---

## 8. Paso 7 · Percentil dentro del grupo (0-100)

Cada indicador, ya corregido, se convierte en su **posición dentro del grupo**:

```
percentil = (puesto en el orden − 0,5) / nº de jugadores × 100
```

- **50 = el jugador mediano del grupo. 90 = en el 10 % mejor.**
- Los empates comparten la posición media.
- En los indicadores de *menos es mejor*, se invierte (100 − percentil).
- Un jugador solo en su grupo recibe 50.

Esto resuelve el problema de las unidades: "% de pase", "duelos por 90" y "xG por
90" no se pueden sumar, pero sus percentiles sí.

> **Consecuencia importante: el 0-100 es relativo a la liga, no absoluto.** Un
> 85 en Serie B y un 85 en Uruguay no son el mismo nivel de jugador. Para
> compararlos está el paso 11 (sección 12): el peso de cada liga.

---

## 9. Paso 8 · Nota del criterio

**Nota del criterio = media simple de los percentiles de sus indicadores.** Con
6 indicadores, cada uno pesa 1/6.

- Todos los indicadores de un criterio **pesan igual**. La única priorización del
  club son los pesos entre criterios.
- **Si a un jugador le falta algún indicador, su criterio queda sin dato.** No se
  promedia lo que haya, porque eso cambiaría silenciosamente qué se está midiendo
  para él frente a sus rivales.
- **Excepción en Wyscout: si un indicador falta en toda la liga** (su columna no
  viene en el export), se quita ese indicador para todos los jugadores de la liga y
  el criterio se calcula con los demás (decidido el 2026-10-31). Así todos se miden
  con lo mismo. El criterio solo queda sin dato si se le caen todos los
  indicadores: hoy, los dos de despejes orientados. Sin esta regla, al central le
  quedaba en Wyscout el 2 % de su perfil; con ella, el 70 %. A cambio, algunos
  criterios se miden con menos señal: `DM_002` (equilibrio defensa-ataque) queda
  solo con interceptaciones. En SICS no se aplica: sus criterios de zona y
  secuencia perderían justo lo que los define.

Cada criterio de cada jugador queda en uno de estos estados:

| Estado | Significa |
|---|---|
| **medido** | Tiene nota 0-100 |
| **sin_dato** | El proveedor lo mide, pero a este jugador le falta alguna estadística. Si le falta a **todo** su grupo, el criterio sale del perfil en ese grupo (sección 10.2) |
| **no_mide** | El proveedor no puede medir este criterio para nadie |

> **La nota del criterio no depende del perfil.** Se calcula una vez por
> jugador. Cambiar de perfil solo cambia los pesos con que se combinan las
> notas, y por eso el cambio en el dashboard es instantáneo.

---

## 10. Paso 9 · Score del perfil: los pesos del club

```
score del perfil = Σ (peso del criterio × nota del criterio)
```

### 10.1 Qué pasa con los criterios que el proveedor no mide

El club repartió sus 100 puntos sin mirar qué se puede medir. Lo que cae en
criterios **no mide** se trata así (decidido el 2026-10-02):

1. Esos criterios **salen del perfil**, para ese proveedor.
2. Su peso **se reparte en proporción** entre los que sí se miden. El perfil
   vuelve a sumar 100 % y **conserva las proporciones** que puso el club entre
   los criterios medibles.

Se acepta que esto cambie el carácter de algunos perfiles: en *Extremo profundo*,
la velocidad (23 % del club) no la mide nadie y pasa a valer 0.

### 10.2 Qué pasa con lo que falta en toda una liga

A veces el proveedor sí mide un criterio, pero **en una liga concreta no hay dato
para nadie**. Hoy pasa con los 15 criterios que necesitan los JSON de SICS, y con
alguna columna que una liga no rellena (p. ej. *Goals Provoked*, que alimenta
`ST_008`, viene vacía en 17 de las 27 ligas de SICS).

Se trata igual que lo no medible (decidido el 2026-10-25): en ese grupo (liga ×
temporada × puesto), **el criterio sale del perfil y su peso se reparte** entre los
que sí tienen dato. Es un hueco que se conoce antes de mirar a ningún jugador.

En Wyscout esto casi no ocurre, porque primero se quitan los indicadores sin dato
(sección 9) y el criterio se cae solo si no le queda ninguno. Hoy pasa con los dos
de despejes orientados (`CB_006`, `FB_008`), que dependen solo de los despejes.

**Por qué importa.** Si ese criterio contara 0 para todos, el score de toda la liga
se hundiría en proporción a lo que falta. Antes del cambio, los laterales de la
Serie A con SICS tenían una media de 27,5 en vez de 50, y nadie pasaba de 38: un
lateral que era el 11.º de 70 aparecía con 32 puntos. Ni "50 = el promedio" ni la
comparación con Wyscout o con otro puesto tenían sentido. Y cuando lleguen los
primeros JSON, los pocos jugadores con esos datos habrían subido de golpe sobre
el resto de su liga.

Lo que **no** cambia: si el dato le falta a **un solo jugador**, ese hueco es suyo
y cuenta 0 (sección 11).

### 10.3 Ejemplo real: Central de área y Central de espacios

Pesos del club y pesos aplicados después de repartir lo no medible (con los JSON de
SICS disponibles; mientras falten, en SICS también salen `CB_001` y `CB_005`, y su
peso se reparte igual entre los demás). En la columna de Wyscout, con el export de
liga sale además `CB_006`, porque no trae despejes: su 2 % se reparte igual.

| Criterio | Club · área | **SICS · área** | **Wyscout · área** | Club · espacios | **SICS · espacios** | **Wyscout · espacios** |
|---|---|---|---|---|---|---|
| CB_001 Defensa de área | 15 % | 18,1 % | 20,8 % | 5 % | 6,8 % | 7,4 % |
| CB_002 Juego aéreo | 16 % | 19,3 % | 22,2 % | 10 % | 13,7 % | 14,7 % |
| CB_003 Coordinación con su línea | 10 % | — | — | 10 % | — | — |
| CB_004 Duelo en la posición | **23 %** | **27,7 %** | **31,9 %** | 10 % | 13,7 % | 14,7 % |
| CB_005 Duelo fuera de la posición | 7 % | 8,4 % | 9,7 % | **27 %** | **37,0 %** | **39,7 %** |
| CB_006 Despejes orientados | 2 % | — | 2,8 % | 2 % | — | 2,9 % |
| CB_007 Vigilancias ofensivas | 5 % | — | — | 15 % | — | — |
| CB_008 Salida de balón | 5 % | 6,0 % | 6,9 % | 10 % | 13,7 % | 14,7 % |
| CB_009 Desplazamiento largo | 2 % | 2,4 % | 2,8 % | 2 % | 2,7 % | 2,9 % |
| CB_010 ABP ofensivo | 6 % | 7,2 % | — | 2 % | 2,7 % | — |
| CB_011 ABP defensivo | 7 % | 8,4 % | — | 5 % | 6,8 % | — |
| CB_012 Continuidad | 2 % | 2,4 % | 2,8 % | 2 % | 2,7 % | 2,9 % |
| **Parte del perfil medible** | | **83 %** | **72 %** | | **73 %** | **68 %** |

Lo que se lee aquí:

- **Cada proveedor deja fuera cosas distintas.** SICS no tiene despejes; Wyscout
  no puede aislar el balón parado. Por eso los pesos aplicados difieren entre
  proveedores para el mismo perfil.
- **Los dos perfiles siguen siendo distintos después del ajuste:** el de área
  sigue mandando en *duelo en la posición* y el de espacios en *duelo fuera de la
  posición*.

### 10.4 El perfil por defecto

Es la **media simple de los perfiles del puesto, ya ajustados**. Así se cumple
que el score por defecto = la media de los scores de los perfiles, y ningún
perfil pesa más que otro (el club no ha dicho que uno importe más).

---

## 11. Paso 10 · Las coberturas

Cada score sale acompañado de tres números:

| Número | Qué dice | Depende de |
|---|---|---|
| **Parte del perfil medible** (`peso_medible`) | Qué parte de los 100 puntos del club cae en criterios que el proveedor puede medir. Central de área con SICS: 83 %. Extremo profundo con SICS: 45 %. | El perfil y el proveedor. Es igual para todos los jugadores. |
| **Parte con dato en su liga** (`peso_grupo`) | De lo medible, qué parte tiene dato en su liga y puesto. Hoy, con SICS en la Serie A: laterales 55 %, centrales 65 %, extremos 69 %, porque faltan los JSON. Con Wyscout, cerca del 97 % en centrales y laterales (faltan los despejes orientados) y 100 % en el resto. | La liga, la temporada y el puesto. |
| **Cobertura del jugador** (`cobertura`) | De lo que tiene dato en su liga, qué parte tiene dato **para este jugador**. 100 % = no le falta nada que sus rivales sí tengan. | Cada jugador. |

En la pantalla de ranking, el primero aparece arriba como **"Parte del perfil que
mide este proveedor"** y el segundo es la columna **"Cobertura"** de la tabla. En
una frase: *el score dice qué tan bien encaja el jugador; la cobertura dice cuánto
de él pudimos ver con datos.*

Si un criterio queda *sin dato* en un jugador, pero sus rivales de liga sí lo
tienen, **no se reparte su peso**: ese jugador simplemente suma menos, y su
cobertura baja. Es una diferencia deliberada respecto de las secciones 10.1 y
10.2. Lo que el proveedor no mide para nadie, o lo que falta en toda la liga, se
conoce de antemano y se reparte; lo que le falta a un jugador concreto es un hueco
suyo, y se muestra en su cobertura. Cuando en una liga faltan criterios para todos,
el ranking lo avisa y los lista.

Parte medible de cada perfil con SICS, para tener la referencia:

| Perfil | Medible |
|---|---|
| Delantero de posición / de movilidad | 95 % |
| 2 altura | 93 % |
| Arquero | 91 % |
| Mediocentro | 88 % |
| 3 altura | 85 % |
| Central de área | 83 % |
| Lateral defensivo | 76 % |
| Central de espacios / Lateral ofensivo | 73 % |
| Extremo de juego | 68 % |
| **Extremo profundo** | **45 %** |

---

## 12. Paso 11 · Comparar jugadores de ligas distintas

> **Cómo leer el score ajustado: qué nivel tendría este jugador si jugara en la
> Serie A ecuatoriana.**
>
> Es la misma frase que muestra el dashboard al activar "Comparar entre ligas".

### 12.1 Por qué hace falta

El score del paso 9 es relativo a la liga: cada jugador se compara solo con los de
su puesto en **su** liga. Por eso no puede ver el nivel de la liga. El mejor
central de Panamá saca un 95 frente a los centrales de Panamá, y el mejor de
Uruguay saca un 95 frente a los de Uruguay. El número es el mismo, aunque los
jugadores no lo sean.

### 12.2 Cómo se compara: dos pasos y una sola lista

**Paso A · Cada uno contra su propia liga.** El central de Ecuador se compara con
los centrales de la Serie A, el de Panamá con los de la LPF y el de Uruguay con los
de la Primera uruguaya. Así sale su **score en su liga**, de 0 a 100: qué tan
bueno es en su contexto.

**Paso B · Todos a la escala de la Serie A.** Cada score se multiplica por el
peso de su liga:

```
score ajustado = score en su liga × peso de su liga × peso de su equipo
```

Con eso todos quedan en la misma unidad, y van **a una sola lista ordenada por el
score ajustado**. Que todo quede "a nivel de Ecuador" no significa que solo se
compare con Ecuador: la Serie A es la unidad de medida común, como convertir
monedas a dólares para poder compararlas.

### 12.3 Qué es el peso de una liga

**Es un multiplicador, no un porcentaje, y no tiene que sumar 100 entre las
ligas.** Cada liga tiene su propio número y se compara solo contra la Serie A:

| Peso | Significa |
|---|---|
| **1** | Mismo nivel que la Serie A. La Serie A vale 1 por definición: es la referencia |
| **más de 1** | Liga más exigente. Un 80 allí vale más que un 80 en la Serie A |
| **menos de 1** | Liga menos exigente. Un 80 allí vale menos que un 80 en la Serie A |

*Pesos inventados, solo para ilustrar. Los reales los define el club.*

| Liga | Peso | Se lee como | Un 80 en esa liga equivale a… |
|---|---|---|---|
| Ecuador Serie A | 1,00 | referencia | 80 |
| Uruguay Primera | 1,10 | 10 % más exigente | 88 |
| Colombia Primera | 1,15 | 15 % más exigente | 92 |
| Panamá LPF | 0,85 | 15 % menos exigente | 68 |
| Ecuador Serie B | 0,80 | 20 % menos exigente | 64 |

Estos pesos suman 4,90, y da igual. Si mañana se añade otra liga, se le pone su
número y las demás no cambian.

> **No confundir con los pesos de los perfiles.** Los pesos de un perfil reparten
> la importancia entre criterios y **sí suman 100 %** (duelo en la posición = 23 %
> del central de área). El peso de una liga dice cuánto vale un score de esa liga
> frente a la Serie A, y va por su cuenta.

**Cómo elegir los números.** La pregunta para el club es: *"un jugador que es el
promedio en esa liga, ¿qué nivel tendría en la Serie A?"*. Si creen que el
promedio de Uruguay sería un 55 y no un 50, el peso de Uruguay es
55 / 50 = **1,10**. Pueden apoyarse en el ranking de ligas de la Conmebol, en el
rendimiento de jugadores que cambiaron de liga o en el criterio de la dirección
deportiva. **Los pesos no se calculan a partir de los datos: los decide el club.**

**Peso de equipo (opcional).** Corrige el contexto dentro de una liga: un equipo
dominante tiene más posesión y rivales replegados, y eso infla algunos números de
sus jugadores. Si no se define, vale 1.

### 12.4 Ejemplo: un central de Ecuador, uno de Panamá y uno de Uruguay

| Central | Liga | Score en su liga | Peso liga | **Score ajustado** | **Posición** |
|---|---|---|---|---|---|
| C | Uruguay Primera | 78 | 1,10 | **85,8** | **1.º** |
| A | Ecuador Serie A | 80 | 1,00 | **80,0** | **2.º** |
| B | Panamá LPF | 90 | 0,85 | **76,5** | **3.º** |

Mirando solo el score en su liga, el panameño parece el mejor (90). Pero es un 90
en una liga menos exigente. Llevados todos a la escala de la Serie A, **el
uruguayo queda primero**: su 78 lo consiguió en una liga más fuerte.

Con peso de equipo: un segundo central uruguayo con 78, pero en un equipo
dominante con peso 0,95, quedaría en 78 × 1,10 × 0,95 = **81,5**.

*Este mismo ejemplo es un test del sistema (`tests/test_contexto.py`): si el
cálculo cambiara, el test fallaría.*

### 12.5 Reglas

- **Un peso por liga, igual para todos los puestos y criterios** (decidido el
  2026-10-08). Un solo número por liga, fácil de definir y de revisar.
- El peso se aplica **al score final del perfil**, no a cada estadística ni a
  cada criterio.
- **Ascendidos y descendidos llevan el peso de la liga en la que juegan ahora**
  (decidido el 2026-10-31). Con el export de liga de Wyscout de 12 meses, un
  jugador de un equipo que descendió de la Serie A tiene score en la Serie A (por
  sus partidos de 2025), pero se ajusta con el peso de la Serie B: pesa menos. Un
  ascendido, al revés. Un descendido puede salir dos veces en la comparación: con
  su tramo en cada liga, los dos con el peso de la actual.
- **Una liga sin peso no entra en la comparación**, y el dashboard la lista aparte
  con el motivo. Nunca se supone que vale 1.
- El ajustado **puede pasar de 100** y no se recorta. Un 95 en Uruguay con 1,10
  da 104,5: en la escala de la Serie A, ese jugador estaría por encima del mejor.
- Siempre **dentro de un mismo proveedor**: los tres centrales medidos con SICS, o
  los tres con Wyscout, nunca mezclados.
- Se aplica **al consultar**: cambiar un peso no obliga a recalcular nada.
- El dashboard muestra siempre **el score en su liga, los pesos y el ajustado
  juntos**. El ajustado nunca va solo.
- El archivo `config/pesos_contexto.yaml` **solo acepta un número mayor que 0, o
  vacío**, por liga. Un desglose por puesto, un texto o un 0 hacen que el sistema
  avise del error en vez de calcular con un dato mal puesto. La Serie A tiene que
  valer 1.

### 12.6 Condiciones para que funcione

1. **Mismo proveedor** para todas las ligas que se comparan.
2. **La liga entera descargada.** Para saber que el panameño es un 90 en Panamá
   hay que tener a todos los centrales de Panamá, no solo a él: el paso A compara
   contra el grupo completo.
3. **El peso de cada liga**, puesto por el club.

### 12.7 Una advertencia honesta

Multiplicar es una **aproximación**. Supone que la diferencia entre dos ligas es
parecida para todos los jugadores, y no siempre es así: entre el mejor de Panamá y
el mejor de Uruguay puede haber más distancia que entre sus jugadores promedio.
Para armar una primera lista de candidatos sirve, y el club puede afinar los pesos
con el tiempo. La decisión final se toma con vídeo y ojeador.

> **Estado: el mecanismo está listo y probado, pero los pesos no.** Solo la Serie
> A tiene peso (1). Serie B, Uruguay, Colombia, Panamá y Venezuela están
> pendientes de que el club los defina. Las ligas que ya tienen datos pero están
> fuera del alcance (Argentina, Paraguay, Chile, Perú, Bolivia, Brasil B y C y
> Centroamérica) también están en `config/pesos_contexto.yaml`, sin peso: si el
> club quiere compararlas, solo tiene que ponérselo. De Panamá no hay todavía datos
> de SICS de liga entera.

---

## 13. Resumen: todas las normalizaciones y escalas

Cada paso del cálculo corrige una cosa distinta. Juntos, en orden:

| # | Normalización | Qué corrige | Cómo | Paso |
|---|---|---|---|---|
| 1 | **Suma de temporada** | Que un partido con pocas acciones pese igual que uno con muchas | Totales de temporada en vez de media de partidos | 3 |
| 2 | **Minutos mínimos (filtro del dashboard)** | Ver solo a jugadores con cierta continuidad | Lo elige el usuario; no cambia ningún score | 4 |
| 3 | **Por 90 minutos** | Que el titular acumule más que el suplente solo por jugar más | Total / minutos × 90 | 5 |
| 4 | **Porcentaje de acierto** | Que mucho volumen esconda mala calidad | Éxitos / intentos, junto al volumen por 90 | 5 |
| 5 | **Sentido** | Que en algunas estadísticas menos es mejor (pérdidas, regateado) | Se invierte el percentil | 5 y 7 |
| 6 | **Corrección por poca muestra** | Resultados extremos por azar con pocos intentos o minutos | Intentos o minutos virtuales con la media del grupo | 6 |
| 7 | **Percentil 0-100 en el grupo** | Unidades distintas (%, por 90, xG) y diferencias de puesto | Posición frente a su liga × temporada × puesto | 7 |
| 8 | **Media dentro del criterio** | Criterios con distinto número de indicadores | Todos los indicadores pesan igual | 8 |
| 9 | **Pesos del perfil, ajustados a lo que tiene dato** | Lo que el club valora, y la parte que el proveedor no mide o que falta en toda la liga | Pesos del club, repartidos sobre lo que tiene dato en el grupo | 9 |
| 10 | **Peso de liga y de equipo** | Que un percentil de una liga no vale lo mismo que el de otra | Score × peso de liga × peso de equipo: qué nivel tendría si jugara en la Serie A | 11 |

Dos ideas para no confundirse:

- **Las normalizaciones 1 a 9 hacen comparables a los jugadores dentro de una misma liga.**
  El resultado es el *score en su liga*, siempre de 0 a 100.
- **La normalización 10 es la única que cruza ligas**, y es opcional: solo se aplica
  cuando en el dashboard se activa "Comparar entre ligas".

---

## 14. Ejemplo completo, de punta a punta (ilustrativo)

*Números inventados para mostrar el mecanismo. Supone que ya están los JSON de SICS.*

**Jugador:** central, Serie A, temporada 2026, **SICS**, 1.800 minutos (20 × 90).
Su grupo: los centrales de la Serie A 2026 medidos con SICS.

**Criterio `CB_004` Duelo en la posición:**

| Indicador | Valor crudo | Tras la corrección | Percentil en el grupo |
|---|---|---|---|
| Duelos defensivos por 90 | 7,1 | 7,0 | 78 |
| % duelos ganados | 68 % | 66 % | 84 |
| Entradas por 90 | 2,0 | 2,0 | 55 |
| % entradas ganadas | 71 % | 67 % | 70 |
| Superado por regate por 90 *(menos es mejor)* | 0,4 | 0,5 | 81 |
| Recuperaciones por 90 | 5,5 | 5,4 | 62 |

**Nota de CB_004** = (78 + 84 + 55 + 70 + 81 + 62) / 6 = **71,7**

Lo mismo para los demás criterios medibles del central. Supongamos:

| Criterio | Nota | Peso SICS · área | Aporte |
|---|---|---|---|
| CB_001 Defensa de área | 65 | 18,1 % | 11,8 |
| CB_002 Juego aéreo | 80 | 19,3 % | 15,4 |
| CB_004 Duelo en la posición | 71,7 | 27,7 % | 19,9 |
| CB_005 Duelo fuera de la posición | 40 | 8,4 % | 3,4 |
| CB_008 Salida de balón | 55 | 6,0 % | 3,3 |
| CB_009 Desplazamiento largo | 50 | 2,4 % | 1,2 |
| CB_010 ABP ofensivo | 60 | 7,2 % | 4,3 |
| CB_011 ABP defensivo | 70 | 8,4 % | 5,9 |
| CB_012 Continuidad | 45 | 2,4 % | 1,1 |
| **Score · Central de área** | | **100 %** | **≈ 66** |

Con los pesos de **Central de espacios** (donde *duelo fuera de la posición*
pesa 37 %), el mismo jugador, con las mismas notas, saca **≈ 56**: es un central
más de área que de espacios.

- **Parte del perfil medible:** 83 % (de área) / 73 % (de espacios).
- **Cobertura del jugador:** 100 %, porque todos sus criterios medibles tienen
  nota.
- **Si se compara entre ligas:** al jugar en la Serie A, peso 1, su ajustado es
  igual a su score.

---

## 15. Lo que el score NO es

- **No es una nota absoluta.** Es una posición frente a su grupo (puesto, liga,
  temporada). Un 70 en una liga débil no equivale a un 70 en una fuerte.
- **No mezcla proveedores.** Un score de SICS y uno de Wyscout del mismo jugador
  son dos lecturas distintas, nunca se promedian.
- **No cubre lo que los datos no ven.** Velocidad, retornos, coordinación de
  línea o comunicación no están en el score. Son del ojeador, y la cobertura dice
  cuánto pesan.
- **No emula al ojeador.** No intenta predecir su valoración 1-2-3: son dos
  lecturas paralelas del mismo catálogo.
- **No compara perfiles entre sí.** Un 70 de *Delantero de posición* (95 %
  medible) y un 70 de *Extremo profundo* (45 % medible) están construidos sobre
  porciones muy distintas del perfil del club.

---

## 16. Qué se puede cambiar sin tocar el código

| Para cambiar… | Se edita… | Efecto |
|---|---|---|
| El peso de un criterio en un perfil, o añadir un perfil | `config/perfiles.yaml` | Reordena el ranking; las notas por criterio no cambian |
| Qué estadísticas miden un criterio | `config/mapeo_<proveedor>.yaml` e `indicadores_<proveedor>.yaml` | Cambia la nota de ese criterio |
| Un mínimo de minutos para entrar al análisis (hoy, ninguno) | `config/filtros.yaml` | Cambia quién entra y el tamaño de los grupos |
| La traducción de posiciones a puestos | `config/puestos.yaml`, `config/formaciones_sics.yaml` | Cambia el grupo de comparación de algunos jugadores |
| El peso de cada liga y equipo | `config/pesos_contexto.yaml` | Cambia solo el score ajustado |

Cada resultado guarda una **huella de la configuración** con la que se calculó
(`version_config`), para poder explicar por qué un jugador cambió de puesto en
el ranking después de una revisión.

---

## 17. Decisiones pendientes que afectan al score

**Preguntas al club** (enviadas aparte, en `Preguntas_club.txt`):

| Pendiente | Qué cambia |
|---|---|
| **El peso de cada liga** (y, si se quiere, de cada equipo) | Sin ellos no se puede comparar entre ligas |
| **Traducción de posiciones a puestos** (doble pivote, carrileros, mediapunta abierto) | El grupo de comparación de esos jugadores |
| **¿Los criterios que solo se aproximan deben pesar menos?** | Hoy pesan igual que los medidos |

**Pendientes técnicos nuestros:**

| Pendiente | Qué cambia |
|---|---|
| **Corrección para métricas de modelo** (xG, xT…) | Hoy van sin corrección por poca muestra |
| **Indicadores de estilo** | Hoy se muestran pero no puntúan |
| **JSON de partidos de SICS** | Hasta que lleguen, los 15 criterios de zona y secuencia salen sin dato en todas las ligas, y su peso se reparte |
| **Export de liga de Wyscout por temporada y completo** | El que hay cubre 12 meses, le faltan 16 columnas y no puntúa a quien tiene menos de 400 minutos. Si Diego lo re-exporta por temporada 2026, con las columnas y con un mínimo más bajo, se reemplazan los archivos y se vuelve a correr |
