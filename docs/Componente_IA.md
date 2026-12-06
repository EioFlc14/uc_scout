# UC Scout · El proyecto y su componente de IA

*Resumen para presentar, para gestión de proyecto. Estado al 2026-12-06, con los
datos al 2026-12-04. Detalle del cálculo en `Calculo_del_score.md` y detalle
académico de la IA en `Memoria_ML.md`.*

---

## 1. Qué es

**UC Scout mide a cada jugador contra el perfil que el club define para cada
puesto, y ordena a los candidatos de mejor a peor ajuste.** Ordena y prioriza; la
decisión es del cuerpo técnico.

- **Cliente:** CD Universidad Católica (Quito).
- **Contexto:** Trabajo de Fin de Máster en IA aplicada al deporte. El componente
  de ML es requisito y núcleo del trabajo (secciones 9-15).
- **Dos usos:** evaluar el **plantel propio** y buscar **jugadores de mercado** con
  el mismo criterio, con su valor de mercado y contrato (de Wyscout).
- **Alcance:** nueve ligas, las que tienen factor del club: Ecuador A y B,
  Colombia, Uruguay, Paraguay, Perú, Venezuela, Panamá y Argentina 2.ª.
- **Entrega:** dashboard local en Streamlit.

## 2. El marco del club

Todas las piezas las define el club:

| Pieza | Qué es |
|---|---|
| **8 puestos** | Arquero, lateral, central, mediocentro, 2.ª altura, 3.ª altura, extremo, delantero (4-3-3) |
| **91 criterios** | Lo que se evalúa en cada puesto (7 a 16 por puesto). P. ej. central: *duelo en la posición*, *juego aéreo*, *salida de balón* |
| **12 perfiles** | Un perfil es un **vector de pesos** sobre los criterios del puesto; suma 100 % |
| **Mapeo criterio → estadísticas** | Qué columnas de cada proveedor miden cada criterio |
| **Factor por liga** | Cuánto vale un score de esa liga frente a la Serie A ecuatoriana |

Cuatro puestos tienen dos perfiles: central (de área / de espacios), lateral
(defensivo / ofensivo), extremo (de juego / profundo) y delantero (de posición /
de movilidad). **El ranking por defecto es la media simple de los perfiles del
puesto**; se puede ordenar por cualquiera de ellos.

Todo esto vive en archivos de configuración (`config/*.yaml`): cambiar un peso,
una métrica o un factor **no requiere tocar código**, y cada resultado guarda la
huella de la configuración con que se calculó.

## 3. Los datos

| Fuente | Qué se usa | Cobertura |
|---|---|---|
| **SICS** | CSV de temporada de liga entera, al 2026-12-04 (un archivo por torneo; los torneos de un año se suman) | 8 ligas, **sin Panamá** (SICS no la tiene). 4.466 jugadores puntuados en 2026 |
| **Wyscout** | Export de liga entera (totales, /90 y %), temporada 2026 al 2026-12-04 | Las 9 ligas. 3.571 jugadores puntuados en 2026. **Sin métricas por debajo de 400'** |

**Valor de mercado y fin de contrato** salen del mismo export de Wyscout (a un
jugador de SICS le llegan por la tabla maestra). Hay dato de valor para el 30-60 %
de un ranking típico y de contrato para el 50-80 %. Es una referencia, no el costo
de un traspaso.

**Regla de oro: los proveedores no se mezclan nunca.** El mismo jugador, en el
mismo partido, tiene 4 regates en Wyscout y 0 en SICS, 11 duelos contra 4: cada
uno cuenta a su manera. Por eso hay **un modelo completo por proveedor**, con su
propio mapeo y sus propios rankings, que se muestran **en paralelo, nunca
promediados**. Una tabla maestra enlaza al mismo jugador en los dos (por equipo,
temporada, nombre y edad) para verlo lado a lado en la ficha: hoy enlaza 4.517
jugadores; 40 quedan en conflicto (homónimos) y no se enlazan.

## 4. Cómo se calcula el score

```
datos ─▶ puesto ─▶ temporada ─▶ indicadores ─▶ shrinkage ─▶ percentil ─▶ criterio ─▶ perfil ─▶ (ajuste liga)
                                                            0-100 en     media de     pesos del
                                                            su grupo     indicadores  club
```

| Paso | Qué se hace | Por qué |
|---|---|---|
| **1. Puesto** | Código de posición del proveedor → uno de los 8 puestos (tabla validada por el club). En Wyscout manda la 1.ª posición del jugador | Decide contra quién se compara |
| **2. Temporada** | Suma de sumas: % = Σ aciertos / Σ intentos; conteos por 90 minutos | Un partido de 3 pases no pesa como uno de 60 |
| **3. Indicadores** | Cada par total/éxito da **dos**: volumen /90 y % de acierto. Los de "menos es mejor" (pérdidas, regateado) se invierten; los de estilo se muestran pero no puntúan | El % no esconde el volumen |
| **4. Shrinkage** | Bayes empírico: Beta-Binomial para %, Gamma-Poisson para /90. Se suman intentos o minutos "virtuales" con la media del grupo; la fuerza se estima de los datos. Las métricas de modelo (xG, xT) y los cocientes van sin corrección | 6 de 8 duelos no es mejor que 90 de 140 |
| **5. Percentil** | Posición dentro del grupo **liga × temporada × puesto**, de 0 a 100. **50 = el mediano, 90 = el 10 % mejor** | Unidades distintas (%, /90, xG) pasan a una escala común |
| **6. Criterio** | Media simple de los percentiles de sus indicadores (todos pesan igual) | La única priorización del club son los pesos entre criterios |
| **7. Perfil** | Σ peso del club × nota del criterio | El score que ordena el ranking |
| **8. Entre ligas** (opcional) | Score × factor de liga | Lleva todo a la escala de la Serie A |

Tres propiedades que conviene repetir:

- **El score es relativo a la liga.** Un 85 en Serie B y un 85 en Uruguay no son
  el mismo jugador. Para compararlos está el paso 8.
- **La nota de cada criterio no depende del perfil.** Se calcula una vez;
  cambiar de perfil solo recombina. Es instantáneo.
- **El grupo de comparación es el puesto, no el perfil.** Un central se compara
  con todos los centrales. El perfil dice qué se premia, no contra quién se mide.

### Factores de liga (del club, 2026-11-28)

| Ecuador A | Colombia | Paraguay | Uruguay | Argentina 2.ª | Perú | Venezuela | Ecuador B | Panamá |
|---|---|---|---|---|---|---|---|---|
| 1,00 | 1,00 | 0,95 | 0,85 | 0,80 | 0,75 | 0,65 | 0,60 | 0,50 |

Un solo factor por liga, igual para todos los puestos. Hay hueco para un factor
por equipo, pero el club no ha dado ninguno: vale 1. Se aplica al consultar
(cambiarlo no recalcula nada), el ajustado puede pasar de 100 y **siempre se
muestra junto al score en su liga**, nunca solo. Ascendidos y descendidos llevan
el factor de la liga en la que juegan ahora.

## 5. Lo que falta: cómo se trata

| Caso | Tratamiento |
|---|---|
| **Criterio que el proveedor no mide** (velocidad, retornos, coordinación de línea…) | Sale del perfil y su peso **se reparte en proporción** entre los medibles (decidido 2026-10-02). Se acepta que desdibuje algunos perfiles |
| **Criterio sin dato en toda una liga** (la liga no trae la columna) | Igual: sale del perfil de ese grupo y se reparte. Si no, la media de la liga se hundiría por debajo de 50 |
| **Columna que falta en todo el export de Wyscout** | Se quita solo ese indicador; el criterio se calcula con los demás |
| **Dato que le falta a un jugador concreto** | **No** se reparte: el criterio cuenta 0 y baja su *cobertura*. Es un hueco suyo |

**Los criterios sin dato no se rellenan con aproximaciones**, ni como puntaje ni
como alerta: quedan como territorio del ojeador. El comportamiento correcto sin
balón no genera evento; hace falta *tracking*, que no está contratado.

### Cómo se reparten los pesos (peso aplicado)

Los criterios sin dato salen del perfil y cada criterio que queda se divide por
la parte que sí se mide. Así **el vector vuelve a sumar 100 % y conserva las
proporciones que puso el club** entre los criterios medidos:

> peso aplicado = peso del club ÷ (suma de los pesos del club con dato)

Ejemplo real: *Central de área*, SICS, Serie A 2026. Con dato hay un 61 % del
perfil; cada peso se divide por 0,61:

| Criterio | Peso del club | Peso aplicado |
|---|---|---|
| Duelo en la posición | 23 % | **37,7 %** |
| Juego aéreo | 16 % | **26,2 %** |
| ABP defensivo / ofensivo | 7 / 6 % | 11,5 / 9,8 % |
| Salida de balón | 5 % | 8,2 % |
| Desplazamiento largo · Continuidad | 2 · 2 % | 3,3 · 3,3 % |
| Defensa de área · Duelo fuera de la posición | 15 · 7 % | — (necesitan el JSON) |
| Coordinación de línea · Vigilancias · Despejes | 10 · 5 · 2 % | — (SICS no los mide) |

Duelo en la posición sigue pesando 1,44 veces Juego aéreo, como en el vector
del club. El reparto se hace **por proveedor, liga y puesto**, porque lo que
falta no es lo mismo en cada grupo. El **perfil por defecto** de un puesto con
dos perfiles es la media de los dos vectores ya ajustados. En el dashboard, la
ficha del jugador muestra las dos columnas (peso del club y peso aplicado), y el
ranking las muestra en «Cómo se reparten los pesos».

### Cuánto del perfil se mide hoy, y cuánto con los JSON

Mediana entre ligas, con los datos del 2026-12-04. **Hoy** es lo que el
proveedor puede medir menos lo que no llega en los archivos. **SICS con JSON** es
lo que se mediría con el JSON de eventos de cada partido, que trae **las
coordenadas de cada acción** (zona, secuencia, ventana de tiempo). Ojo: el JSON
no es *tracking*. El JSON registra solo la acción con balón y dónde ocurrió; el
*tracking* sigue a los 22 jugadores todo el tiempo, y es lo único que mediría
velocidad, retornos o coordinación de línea.

| Perfil | SICS hoy | SICS con JSON | Ganancia | Wyscout hoy | Wyscout con las 16 columnas |
|---|---|---|---|---|---|
| Arquero | 91 % | 91 % | — | 84 % | 84 % |
| Delantero de posición / de movilidad | 78 % | 95 % | +17 * | 76 / 83 % | igual |
| Mediocentro | 66 % | 88 % | +22 | 71 % | 71 % |
| 3 altura | 70 % | 85 % | +15 | 51 % | 51 % |
| Central de área | 61 % | 83 % | +22 | 70 % | 72 % |
| Central de espacios | 41 % | 73 % | **+32** | 66 % | 68 % |
| Lateral defensivo | 41 % | 76 % | **+35** | 55 % | 57 % |
| Lateral ofensivo | 41 % | 73 % | **+32** | 54 % | 56 % |
| 2 altura | — | 93 % | nuevo ** | 46 % | 46 % |
| Extremo de juego | 44 % | 68 % | +24 | 44 % | 44 % |
| **Extremo profundo** | **33 %** | **45 %** | +12 | **33 %** | **33 %** |

**El JSON de partido solo existe en SICS.** Wyscout no entrega coordenadas en
nuestros exports. Lo que le falta a Wyscout son 16 columnas que el export de liga
no trae (despejes, balones perdidos y recuperados…). Con ellas solo ganaría 2
puntos en centrales y laterales, porque casi todas solo reducen el número de
indicadores de un criterio y no lo dejan sin dato. Varios criterios de zona y
secuencia (defensa de área, duelo fuera de la posición) Wyscout los mide con
totales de temporada, sin saber dónde ocurrió la acción; otros (tiros por zona,
remate de cabeza, control del ritmo) no los puede medir con ningún export.

\* De los 17 puntos del delantero, 7 son del JSON (toma de decisión en el área)
y 10 de *Generar peligro individual*: SICS deja vacía la columna `Goals Provoked`
en la mayoría de las ligas. \*\* Con el JSON, el sistema táctico y la casilla de
cada jugador separarían el 2 altura del mediocentro, cosa que el CSV no permite.

Los 15 criterios que dependen del JSON son de zona (defensa del área propia,
duelo fuera de la posición), de secuencia (relación con el extremo, defensa de
pared, juego interior) y de ventana de tiempo (pase bajo presión, control del
ritmo). La lectura del JSON y sus 28 métricas están programadas y probadas con un
partido, pero **los JSON no llegaron**. Los laterales y los centrales de espacios
son los que más pierden. *Extremo profundo* se queda en 45 % incluso con el JSON,
porque su criterio principal (velocidad, 23 %) solo lo mide el *tracking*.

## 6. Reglas y exclusiones

- **Solo entran las nueve ligas con factor del club.** Lo demás descargado
  (Bolivia, Brasil, Chile, Argentina 1.ª, Centroamérica) no se puntúa.
- **Sin mínimo de minutos para entrar**: todo jugador con puesto y minutos se
  puntúa; el shrinkage protege a quien jugó poco. El mínimo es un filtro del
  dashboard.
- **Wyscout: menos de 400' no se puntúa** (Wyscout no calcula sus /90 ni %).
  Esos jugadores sí tienen score de SICS si su liga está en SICS.
- **Wyscout: solo equipos de la liga.** Quien se fue a una liga no cubierta sale;
  quien se fue a otra cubierta se queda en su liga anterior.
- **Panamá solo con Wyscout.** El **2.ª altura solo con Wyscout**: SICS no
  distingue interior de pivote y todo va a Mediocentro.
- **El sistema no emite la nota 1-2-3 del ojeador** ni intenta predecirla: son
  dos lecturas paralelas del mismo catálogo.
- **No se convierten scores entre proveedores** ni se compara a jugadores
  medidos con proveedores distintos en un mismo ranking.
- **No se comparan perfiles entre sí**: un 70 de delantero (95 % medible) y un 70
  de extremo profundo (45 %) se construyen sobre porciones distintas del perfil.

## 7. El dashboard

Se ven siempre las cinco pestañas.

| Pestaña | Para qué |
|---|---|
| **Ranking** | Jugadores de un puesto ordenados por el perfil elegido, con valor y contrato. Interruptor "Comparar entre ligas" |
| **Ficha del jugador** | Nota por criterio, peso del club y peso aplicado, indicadores con su valor y percentil; el mismo jugador en SICS y Wyscout lado a lado |
| **Parecidos** | El componente de IA (sección 13) |
| **Cobertura** | Qué parte de cada perfil mide cada proveedor |
| **Configuración** | Cambiar el peso de cada liga (Ecuador A fija en 1). Reordena al instante el ranking entre ligas y el score ajustado; el score dentro de cada liga no cambia. Los cambios se guardan solos y se mantienen al recargar o reiniciar; los pesos oficiales siguen en `config/pesos_contexto.yaml` y «Restaurar» vuelve a ellos |

Filtros a demanda (no cambian el score de nadie): minutos, edad, **pie
dominante**, valor de mercado máximo y vencimiento de contrato. En el ranking,
«Cómo se reparten los pesos del perfil» muestra el peso del club y el aplicado de
cada criterio.

## 8. Estado

| | |
|---|---|
| Ingesta, scoring, ajuste por liga y dashboard | Funcionando con datos reales de las 9 ligas, al 2026-12-04 |
| Componente de IA | Hecho y medido (secciones 9-15) |
| Informe del plantel para el cuerpo técnico | Se usó en las sesiones con el cuerpo técnico; el Excel y su generador se retiraron del repositorio el 2026-12-06 (quedan en git) |
| Pendiente | Actualizar los exports periódicamente; módulo de NLP (sin empezar); redacción de la memoria |
| Tests | 86 en verde, tras la limpieza del código (2026-12-06) |

**Se programó y no forma parte del resultado final.** Lo que no se usaba se retiró
del código el 2026-12-06 (queda en el historial de git):

| Pieza | Por qué no se usa | Hoy |
|---|---|---|
| Lectura del JSON de eventos de SICS, 28 métricas de zona y secuencia, puesto por sistema táctico | Los JSON de partido no llegaron ni se esperan | Retirada. Las 28 métricas siguen nombradas en la configuración, sin dato |
| CSV de SICS por partido | Solo se usa el CSV de temporada | Retirado |
| Export de Wyscout por jugador (19 planteles, carrera 2015-2025) | Para 2026 lo sustituye el export de liga; solo daba pares para la métrica de «Parecidos» en 3 puestos de Wyscout (1-4 puntos) | Retirado |
| Cliente de Transfermarkt (valor, contrato, agente, cesión) | Probado con 3 jugadores, nunca se corrió sobre los datos reales; valor y contrato vienen de Wyscout | Retirado |
| Factor por equipo | El club no dio valores | Queda el hueco en la configuración |
| Detalle por partido en la ficha | Los exports de liga traen totales de temporada, no partido a partido | Queda; muestra la fila de temporada |
| Liga sintética de demostración | Solo para pruebas | Retirada; los tests usan la Serie A real |

---

# Componente de IA

## 9. En una frase

El sistema **busca, en las nueve ligas, los jugadores que más se parecen a uno
dado en lo que el club valora**, con una medida de "parecido" que se aprende de
los propios datos y se valida sin pedirle etiquetas a nadie.

Caso de uso: *"se va nuestro central; dame los 10 centrales más parecidos a él
según nuestro perfil de central de espacios"*.

## 10. Por qué este enfoque (y no otro)

Las ideas obvias se descartaron porque chocan con las reglas del sistema o porque
no hay con qué entrenarlas:

| Idea | Por qué no |
|---|---|
| Predecir la nota del ojeador | Esos datos nunca van a estar disponibles |
| Convertir datos de Wyscout a SICS | Miden distinto; convertirlos fabrica datos |
| Predecir velocidad, retornos, juego sin balón | No hay etiqueta: hace falta *tracking* |
| xG propio o valor de la acción | Requiere el eventing (JSON) de SICS, que no va a llegar |

Queda un problema **no supervisado**: similaridad entre jugadores. El riesgo de lo
no supervisado es que "no se puede validar". Aquí sí se puede.

## 11. La idea clave: una etiqueta gratis

SICS entrega un archivo **por torneo** (Apertura, Clausura, Intermedio). El mismo
jugador aparece dos o tres veces en la misma liga, con partidos y rivales
distintos. Eso da una etiqueta real: **"estas dos filas son la misma persona"**.

- **2.134 pares** (4.268 contando las dos direcciones) en las ligas de SICS con
  más de un torneo.
- **Para validar**: un buen método debería encontrar al propio jugador en el otro
  torneo como su vecino más cercano (*top-1*).
- **Para aprender**: lo que cambia entre los dos torneos del mismo jugador es
  ruido (rival, contexto, muestra); lo que se mantiene es su identidad.

Protocolo: validación cruzada de 5 pliegues **agrupados por jugador** (nunca el
mismo jugador en entrenamiento y prueba), 3 semillas.

## 12. Qué se construyó

Entrada: por jugador, sus **indicadores** (10-38 por puesto), cada uno como
percentil dentro de su liga y puesto. Una matriz por proveedor y puesto.

| Pieza | Qué hace | Tecnología |
|---|---|---|
| Línea base | Coseno sobre los indicadores | NumPy |
| PCA | Compresión lineal | scikit-learn |
| Autoencoder con máscara | Compresión no lineal que tolera huecos | Keras / TensorFlow |
| Métrica aprendida | Aprende de los pares qué es "identidad" y qué es "ruido" | NumPy |
| Red contrastiva | Red siamesa con pérdida InfoNCE, sobre la métrica | Keras / TensorFlow |
| Arquetipos | k-means validado contra una referencia nula | scikit-learn |

## 13. Resultados

**Encontrarse a sí mismo en otro torneo** (*top-1*, SICS):

| | Central | Lateral | Mediocentro | Extremo | Delantero |
|---|---|---|---|---|---|
| Coseno (línea base) | 33 % | 35 % | 37 % | 37 % | 37 % |
| PCA / autoencoder (16 dim.) | 32 / 29 % | 32 / 26 % | 37 / 35 % | 35 / 32 % | 34 / 31 % |
| Métrica aprendida (lineal) | 33 % | 34 % | 41 % | 40 % | 38 % |
| Red contrastiva | 33 % | 35 % | **42 %** | **41 %** | **39 %** |

Cada búsqueda es entre unos 12-17 candidatos, así que el azar daría un 6-8 %: los
métodos multiplican el azar por cinco o seis. Las cifras solo se comparan entre sí.

1. **Comprimir pierde identidad.** PCA y autoencoder quedan por debajo del coseno.
2. **Aprender de los pares ayuda**, sobre todo en mediocentros y extremos (+2 a +4).
3. **La red neuronal no supera claramente al método lineal** (≈ +1 punto, dentro
   del ruido). Respuesta honesta a "¿ML o deep learning?": **el deep learning no
   gana por defecto**.
4. **Donde el deep learning sí gana: completar datos que faltan.** El autoencoder
   deduce indicadores ocultos mejor que el PCA en 11 de 15 casos. No se usa para
   inventar scores.
5. **No hay arquetipos claros** (silueta 0,21-0,27): los jugadores forman un
   continuo. Por eso se ofrece "parecidos a X" y no etiquetas de tipo de jugador.

## 14. Cómo llega al usuario

Pestaña **Parecidos** (se activa al arrancar, ver sección 7): clic en el jugador del ranking → los 10 más parecidos, de
todas las ligas o solo de la suya, con el motivo (*"Duelos aéreos ganados/90 —
Juego aéreo"*).

- **Parecidos en lo que el club valora**: cada indicador pesa lo que pesa su
  criterio en el perfil elegido. Cambiar de perfil cambia la lista.
- **Hallazgo técnico**: la métrica aprendida completa (*whitening*) es invariante a
  reescalar columnas y **borraba en silencio los pesos del club**. Con pesos se usa
  una métrica **diagonal**, que los respeta y mejora en 10 de 12 combinaciones.
- **Decisión automática**: en cada puesto se usa la métrica aprendida **solo si
  mejora en validación cruzada** con los datos de esa corrida.
- **Ligero en producción**: el dashboard solo usa NumPy; TensorFlow queda en un
  grupo opcional (`ml`), solo para los experimentos.

## 15. Límites de la IA

- **Se valida la identidad, no la utilidad.** Que reconozca al mismo jugador es
  condición necesaria; si los parecidos son buenos sustitutos lo dice el cuerpo
  técnico.
- **Parecido no es nivel.** Para el nivel está el ranking.
- **Entre ligas se compara el perfil relativo a cada liga**, no el nivel absoluto.
- **Wyscout tiene menos datos** (mínimo de 400') y una sola temporada por
  jugador: no hay pares para aprender la métrica, y en Wyscout «Parecidos»
  compara sin ella.

**Siguiente paso: módulo de NLP**, informes en texto desde los scores ("por qué
estos 10 se parecen a nuestro central"). Regla fija: el modelo redacta, **no pone
números** que no salgan del sistema. Falta elegir modelo (API o local) e informes.

## 16. Reproducir

| Qué | Comando o ruta |
|---|---|
| Pipeline completo (~3 min) | `uv run python -m uc_scout.pipeline` |
| Dashboard | `uv run streamlit run src/uc_scout/app/app.py` |
| Experimentos de ML (~70 min) | `uv run --group ml python -m uc_scout.ml.experimento` → `docs/ML_resultados/` |
| Tests | `uv run pytest` |
