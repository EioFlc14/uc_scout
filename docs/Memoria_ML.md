# Componente de aprendizaje automático: similaridad entre jugadores

*Borrador del capítulo de ML de la memoria del TFM. Cifras de
`docs/ML_resultados/` (corrida completa del 2026-12-05, con los datos al
2026-12-04; la primera fue el 2026-11-15), reproducibles con
`uv run --group ml python -m uc_scout.ml.experimento`.*

## 1. Planteamiento

El sistema puntúa a cada jugador contra los perfiles que define el club. El
componente de ML responde a otra pregunta, complementaria: **¿qué jugadores se
parecen a uno dado?** Es la búsqueda que hace un director deportivo cuando pierde
a un titular y busca un reemplazo en otra liga.

Antes de elegir el método se descartaron, por el propio diseño del sistema,
varias tareas supervisadas tentadoras:

| Idea | Por qué no |
|---|---|
| Predecir la valoración del ojeador | Esos datos no existen en el sistema |
| Traducir scores de Wyscout a SICS | Los proveedores miden distinto (4 regates contra 0 para el mismo jugador y partido); convertir uno en otro fabrica datos |
| Predecir criterios sin dato (velocidad, retornos) | No hay etiqueta: el comportamiento no genera evento, haría falta tracking |
| Modelos de valor de la acción o xG propio | Necesitan el eventing de SICS, y no se dispone de los JSON de partido |

Queda un problema **sin etiquetas del club**. Lo que sigue muestra que, aun así,
existe una señal supervisada real en los datos y que sirve para entrenar y para
validar.

## 2. Datos

- **SICS**: CSV de temporada de liga entera de las ocho ligas del alcance que
  cubre (Ecuador A y B, Colombia, Uruguay, Paraguay, Perú, Venezuela y
  Argentina 2.ª; Panamá no existe en SICS), actualizado al 2026-12-04: 14 liga ×
  torneo. SICS entrega **un archivo por torneo** (Apertura, Clausura, Intermedio).
  El ranking del sistema los junta en un año, pero el ML trabaja con la fila por
  torneo, que es la que da los pares (§3).
- **Wyscout**: export de liga entera de las nueve ligas del alcance, temporada
  2026 al 2026-12-04. Wyscout no calcula métricas por debajo de 400 minutos, así
  que esos jugadores no entran.
- **Unidad de análisis**: la fila jugador × liga × torneo, descrita por sus
  **indicadores** (el percentil 0-100 de cada indicador dentro de su grupo
  puesto × liga × torneo), no por los 5-10 criterios del puesto. Se excluyen los
  indicadores de estilo (sin sentido definido).
- **Reglas heredadas del sistema**: una matriz por proveedor y por puesto, nunca
  mezclados; una fila con más del 25 % de indicadores sin dato se descarta; un
  indicador presente en menos de la mitad del puesto se descarta.

| Proveedor | Puesto | Filas | Indicadores |
|---|---|---|---|
| SICS | Arquero | 479 | 15 |
| SICS | Central | 1.079 | 22 |
| SICS | Lateral | 1.100 | 30 |
| SICS | Mediocentro | 1.139 | 21 |
| SICS | 3 altura | 253 | 38 |
| SICS | Extremo | 1.291 | 30 |
| SICS | Delantero | 1.025 | 36 |
| Wyscout | Arquero | 277 | 10 |
| Wyscout | Central | 643 | 17 |
| Wyscout | Lateral | 671 | 18 |
| Wyscout | Mediocentro | 236 | 15 |
| Wyscout | 2 altura | 459 | 14 |
| Wyscout | 3 altura | 162 | 20 |
| Wyscout | Extremo | 572 | 14 |
| Wyscout | Delantero | 551 | 24 |

SICS no distingue al interior del pivote, así que no tiene 2 altura. En total
son 6.366 filas de SICS de 4.358 jugadores, con 87 indicadores distintos entre
puestos.

Cada indicador se representa como z = (percentil − 50) / 50 ∈ [−1, 1], de modo
que 0 es el jugador mediano del grupo.

## 3. La señal autosupervisada

Un mismo jugador aparece en **dos o más torneos de la misma liga** (Apertura y
Clausura). Las dos filas son dos mediciones independientes del mismo futbolista,
con partidos, rivales y minutos distintos. Eso da una etiqueta real sin pedírsela
a nadie: **"estas dos filas son la misma persona"**. En SICS hay **2.134 pares** de filas (4.268 contando las dos direcciones)
en las siete ligas con más de un torneo; la Primera Nacional argentina es un solo
torneo y no aporta pares.

La etiqueta sirve para dos cosas:

1. **Validar la similaridad.** Si un método de similaridad es bueno, la fila del
   Apertura de un jugador debería tener como vecino más cercano su propia fila
   del Clausura, entre todos los jugadores del mismo puesto y liga.
2. **Aprenderla.** Lo que cambia entre los dos torneos del mismo jugador es ruido
   (rival, contexto, varianza de muestra chica); lo que se mantiene es identidad.
   Una métrica que pese lo segundo y descuente lo primero debería encontrar
   mejores parecidos.

**Métricas de validación.** Para cada par y cada dirección se ordena a todos los
candidatos del mismo puesto, liga y otro torneo por similaridad coseno:

- **top-1**: la fila verdadera sale primera;
- **top-5**: sale entre las cinco primeras;
- **MRR**: media de 1 / posición.

**Protocolo.** Validación cruzada de 5 pliegues **agrupados por jugador**: un
jugador nunca está a la vez en entrenamiento y en prueba, y los candidatos son
solo los jugadores del pliegue de prueba. Se repite con 3 semillas y se reporta
la media ± desviación. Como el top-1 depende del número de candidatos, solo se
comparan cifras medidas con el mismo protocolo.

## 4. Métodos

Cada método produce un vector por fila; la similaridad es siempre el coseno.

| Método | Qué es | Módulo del máster |
|---|---|---|
| **Crudo** | Coseno sobre los indicadores, sin modelo | línea base |
| **PCA 16** | Proyección a 16 componentes; imputación iterativa de huecos | 4 (scikit-learn) |
| **Autoencoder 16** | Autoencoder con máscara (abajo), código de 16 dimensiones | 5 (Keras) |
| **Métrica lineal** | Blanqueo con la covarianza de las diferencias entre pares | 4 (aprendizaje de métricas) |
| **Red contrastiva** | Red siamesa con pérdida InfoNCE, residual sobre la métrica lineal | 5 (Keras) |

### 4.1 Autoencoder con máscara

Los datos deportivos son **dispersos y ruidosos** (módulo 5, tema 4): a muchos
jugadores les falta algún indicador. El autoencoder recibe los huecos a 0 y la
**pérdida solo cuenta las celdas observadas**, así que nunca aprende a reproducir
un hueco como si fuera un dato.

- Arquitectura: Dropout 0,2 → Dense 32 (GELU, L2 1e-4) → Dense d →
  Dense 32 (GELU) → Dense n.
- Entrenamiento: Adam (lr 3e-3), lotes de 128, 15 % de validación y parada
  temprana con paciencia 20.
- Se implementó en Keras 3 sobre TensorFlow 2.21.

### 4.2 Métrica lineal aprendida

Sea D la matriz de diferencias z_a − z_b de los pares de entrenamiento y
C = cov(D) + λI, con λ = 1e-3. La transformación es W = C^(−1/2), normalizada
espectralmente. Las direcciones en que un mismo jugador varía mucho entre
torneos se encogen, y las estables se amplían. Es una distancia de Mahalanobis
sobre el ruido intra-jugador. Se ajusta una por puesto.

### 4.3 Red contrastiva

Para cada fila, e = normaliza(z · W_puesto + g(z, máscara, puesto)):

- W_puesto se **inicializa con la métrica lineal** de ese puesto y es entrenable;
- g es un MLP (Dropout 0,1 → Dense 64 GELU → Dense n) con la **última capa
  inicializada a cero**, así que la red arranca exactamente en la métrica lineal
  y solo puede mejorarla;
- la pérdida es InfoNCE con temperatura entrenable;
- los lotes son de una sola liga y puesto, de 64 jugadores sin repetir, para que
  los negativos sean difíciles;
- se para cuando deja de mejorar la InfoNCE de validación (15 % de jugadores,
  paciencia 15).

Es la tercera versión:

| Versión | Diseño | Resultado |
|---|---|---|
| v1 | Lotes de ligas mezcladas, sin residual | Por debajo del crudo: los negativos eran demasiado fáciles |
| v2 | Lotes de una liga, residual sobre una métrica común a todos los puestos | Mejoró su punto de partida, pero no llegó a la métrica por puesto |
| v3 | W por puesto y entrenable | Igual o algo por encima de la métrica lineal (la que se reporta) |

## 5. Resultados

### 5.1 Autoencoder frente a PCA (d = 4)

R² sobre jugadores no vistos, en dos tareas:

- **reconstruir** al jugador completo;
- **deducir** un 20 % de indicadores ocultos a propósito.

| Proveedor · puesto | Reconstrucción: AE | Reconstrucción: PCA | Imputación: AE | Imputación: PCA |
|---|---|---|---|---|
| SICS · Arquero | 0,534 | 0,554 | **0,209** | 0,123 |
| SICS · Central | 0,518 | 0,524 | **0,299** | 0,266 |
| SICS · Lateral | 0,408 | 0,408 | **0,227** | 0,193 |
| SICS · Mediocentro | 0,634 | 0,640 | 0,424 | 0,424 |
| SICS · 3 altura | 0,407 | 0,445 | 0,277 | **0,322** |
| SICS · Extremo | 0,439 | 0,440 | 0,274 | **0,277** |
| SICS · Delantero | 0,443 | 0,444 | 0,293 | **0,300** |
| Wyscout · Arquero | 0,679 | 0,698 | **0,248** | −0,158 |
| Wyscout · Central | 0,611 | 0,617 | **0,346** | 0,259 |
| Wyscout · Lateral | 0,501 | 0,511 | **0,246** | 0,135 |
| Wyscout · Mediocentro | 0,720 | 0,752 | **0,448** | 0,388 |
| Wyscout · 2 altura | 0,569 | 0,581 | **0,246** | 0,032 |
| Wyscout · 3 altura | 0,462 | 0,505 | **0,203** | 0,168 |
| Wyscout · Extremo | 0,495 | 0,526 | **0,161** | −0,074 |
| Wyscout · Delantero | 0,486 | 0,492 | **0,275** | 0,221 |

- **Al reconstruir**, el PCA va igual o por delante en todos los casos: menos de
  1 punto en cinco de los siete puestos de SICS (2 en Arquero y 4 en 3 altura) y
  1-3 puntos en Wyscout.
- **Al deducir lo que falta**, el autoencoder gana en **11 de 15** casos, empata en
  uno (SICS · Mediocentro) y gana en los 8 de Wyscout, a veces donde el PCA no
  llega ni a la media: en Arquero, 0,25 contra −0,16, y en Extremo, 0,16 contra
  −0,07. En SICS pierde por menos de un punto en Extremo y Delantero y por 4,5 en
  3 altura, el puesto con más indicadores y menos filas. Es la ventaja propia del
  deep learning en este problema: la máscara en la pérdida y la no linealidad
  aprovechan los datos incompletos mejor que una proyección lineal.

Este resultado **no se usa para rellenar scores**: un indicador deducido no es un
dato medido, y el sistema no inventa datos donde no los hay.

### 5.2 Recuperación del mismo jugador (SICS)

Top-1, con los candidatos del pliegue de prueba:

| Puesto | Pares | Crudo | PCA 16 | AE 16 | Métrica lineal | Contrastiva |
|---|---|---|---|---|---|---|
| Arquero | 298 | **39,8 ± 3,6** | 39,7 | 37,2 | 36,1 ± 2,5 | 36,6 ± 3,2 |
| Central | 792 | 32,8 ± 1,0 | 31,8 | 29,3 | **33,3 ± 0,3** | 32,9 ± 1,6 |
| Lateral | 792 | 34,7 ± 0,6 | 31,6 | 25,7 | 33,8 ± 1,5 | **35,1 ± 1,3** |
| Mediocentro | 758 | 37,2 ± 1,2 | 37,1 | 34,8 | 41,4 ± 1,8 | **42,2 ± 0,9** |
| 3 altura | 136 | **67,6 ± 3,9** | 65,4 | 63,5 | 57,4 ± 1,9 | 60,0 ± 1,7 |
| Extremo | 888 | 37,2 ± 0,9 | 35,1 | 31,6 | 39,5 ± 0,5 | **41,2 ± 1,9** |
| Delantero | 604 | 37,4 ± 0,4 | 34,2 | 31,2 | 37,6 ± 0,9 | **38,9 ± 1,6** |

"Pares" cuenta las dos direcciones de cada par. El MRR y el top-5 ordenan igual.
Por ejemplo, el top-5 del Extremo es 77,8 % con el crudo, 78,6 % con la métrica
lineal y 79,4 % con la red contrastiva.

Lectura:

1. **Comprimir pierde identidad.** PCA y autoencoder a 16 dimensiones quedan por
   debajo del crudo en todos los puestos. Lo que distingue a un jugador de otro
   está en el detalle que una compresión descarta como ruido. (Las pruebas
   previas a 4 dimensiones perdían todavía más.)
2. **Aprender del par ayuda, pero menos que antes.** Con los datos al día, el
   crudo mejora 2-5 puntos en todos los puestos (más partidos por torneo, filas
   más estables), y la ventaja de la métrica lineal se achica: gana en cuatro de
   siete puestos, sobre todo en Mediocentro (+4,2) y Extremo (+2,3), empata en
   Central y Delantero, y pierde en Lateral (−0,9) y Arquero (−3,7).
3. **La red contrastiva queda igual o algo por encima de la lineal.** Le gana en
   seis de siete puestos, por 0,5-2,6 puntos (media ≈ +1), casi siempre dentro de
   la desviación entre semillas. En la corrida del 2026-11-15, con ~3.100 pares,
   empataban dentro de ±1 punto; con ~4.300 pares la red empieza a sacar algo.
   La lectura para la pregunta ML frente a DL (módulo 5, tema 5) se mantiene:
   **el deep learning no gana por defecto**, y la estructura que identifica a un
   jugador es en su mayor parte lineal. Pero la diferencia a favor de la red
   crece con los datos, lo que sugiere (sin probarlo) que con más pares podría
   separarse de la lineal.
4. **3 altura es la excepción.** Tiene 38 indicadores y solo 136 pares, así que
   estimar una covarianza de 38 × 38 con tan pocos pares sobreajusta, y nada le
   gana al crudo. Arquero, con 298 pares, va en la misma dirección.

### 5.3 Indicadores frente a criterios

Medido el 2026-11-15, no repetido con los datos de diciembre. Con la liga entera como conjunto de candidatos (más difícil que el pliegue), los
indicadores recuperan cerca del **doble** que los scores de criterio:

| Puesto | Indicadores | Criterios |
|---|---|---|
| Central | 10,0 % | 5,9 % |
| Extremo | 14,3 % | 6,4 % |

Cinco a diez criterios por puesto son pocos números para distinguir a un jugador
entre cientos.

### 5.4 Arquetipos

Medido el 2026-11-15. Con k-means sobre la forma del perfil (a cada jugador se le resta su media) la
silueta queda entre 0,21 y 0,27. Eso apenas supera la de una referencia nula con
la misma covarianza. **No hay grupos claros**: los jugadores de un puesto forman
un continuo. Por eso el sistema ofrece "parecidos a X" y no etiquetas de
arquetipo.

## 6. Integración en el sistema

La pestaña **Parecidos** del dashboard responde a la pregunta del club: "se va
un jugador, ¿quién se le parece en lo que valoramos?". Desde el 2026-12-05:

- compara por indicadores **ponderados por el perfil del club** elegido: cada
  estadística pesa lo que pesa su criterio en el perfil, repartido entre los
  indicadores del criterio, igual que en el score;
- con pesos, la métrica aprendida es **diagonal**: una escala por indicador,
  1 / desviación de su diferencia entre dos torneos del mismo jugador. La
  completa (§4.2) no sirve aquí, y es un hallazgo en sí: el blanqueo es
  invariante a reescalar columnas, así que **borra cualquier ponderación** (con y
  sin pesos daba el mismo top-1). La diagonal conserva los pesos y mejora al
  coseno ponderado en 10 de 12 combinaciones de puesto y proveedor, por 1-5
  puntos (SICS Extremo 31 → 36 %, Delantero 35 → 39 %);
- la descripción que sigue es la de la versión sin pesos (2026-11-15), que queda
  en los experimentos:
- compara por indicadores por defecto, dentro de un proveedor y un puesto;
- para cada puesto, una validación cruzada de 5 pliegues con los datos de esa
  corrida decide si usar la métrica aprendida: **solo se usa si mejora el top-1**
  (`similaridad.metrica_para`). Con los datos del 2026-12-04 se usa en 4 de 7
  puestos de SICS (Central, Mediocentro, Extremo, Delantero; no en Arquero,
  Lateral ni 3 altura). En Wyscout se usaba en 3 de 8 (Arquero, Lateral, Extremo)
  con pares de las temporadas del export por jugador; ese export se retiró el
  2026-12-06 y, sin pares, Wyscout compara sin métrica aprendida;
- muestra con qué cifra se tomó la decisión;
- explica cada parecido con los tres indicadores en que los dos jugadores se
  apartan de la mediana en la misma dirección;
- pondera cada estadística por el peso de su criterio en el perfil elegido (la
  comparación por criterios, línea base de los experimentos, ya no está en el
  dashboard).

TensorFlow queda en un grupo de dependencias opcional (`ml`): el dashboard solo
usa la métrica lineal, que es NumPy. La red le saca un punto de media, que no
compensa cargar TensorFlow en la app.

## 7. Limitaciones

- **La validación mide identidad, no utilidad.** Que un método reencuentre al
  mismo jugador es condición necesaria para que sus parecidos tengan sentido,
  pero no garantiza que el cuerpo técnico los considere buenos sustitutos. Esa
  validación queda para las sesiones con el club.
- **Los pares son de una misma liga y temporada.** La métrica aprende qué varía
  entre torneos, no entre ligas. Comparar entre ligas usa el perfil relativo a
  cada liga, no el nivel.
- **Sin el eventing de SICS** faltan los indicadores de zona y secuencia; con los
  JSON la matriz crecería y la comparación ML frente a DL podría cambiar.
- **Wyscout** tiene pocas filas por puesto (162-671, por el corte de 400 minutos)
  y la decisión de usar la métrica se toma por 1-3 puntos.

## 8. Reproducibilidad

| Qué | Dónde |
|---|---|
| Código | `src/uc_scout/ml/`: `indicadores.py`, `metrica.py`, `recuperacion.py`, `redes.py`, `similaridad.py`, `experimento.py` |
| Experimentos | `uv run --group ml python -m uc_scout.ml.experimento` (unas 2 h); `--rapido`: una semilla y solo Central, unos 7 min |
| Resultados | `docs/ML_resultados/` (`reconstruccion.csv`, `recuperacion.csv`, `resumen.md`) |
| Tests | `tests/test_ml_metrica.py`: con datos sintéticos de verdad conocida, la métrica aprendida mejora la recuperación, la recuperación perfecta da 1,0 y la aleatoria queda cerca del azar |
