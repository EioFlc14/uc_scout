# UC Scout · Componente de IA

*Resumen para gestión de proyecto. Estado al 2026-12-05, con los datos al
2026-12-04. Detalle académico completo en `Memoria_ML.md`.*

---

## 1. En una frase

El sistema **busca, en ocho ligas, los jugadores que más se parecen a uno dado
en lo que el club valora**, con una medida de "parecido" que se aprende de los
propios datos y se valida sin pedirle etiquetas a nadie.

Caso de uso: *"se va nuestro central; dame los 10 centrales más parecidos a él
según nuestro perfil de central de espacios"*.

## 2. Por qué este enfoque (y no otro)

El TFM exigía un componente de ML. Las ideas obvias se descartaron porque
chocan con las reglas del sistema o porque no hay con qué entrenarlas:

| Idea | Por qué no |
|---|---|
| Predecir la nota del ojeador | Esos datos nunca van a estar disponibles |
| Convertir datos de Wyscout a SICS | Miden distinto (4 regates contra 0 para el mismo jugador y partido); convertirlos fabrica datos |
| Predecir velocidad, retornos, juego sin balón | No hay etiqueta: hace falta *tracking*, que no tenemos |
| xG propio o valor de la acción | Requiere el eventing (JSON) de SICS, que no va a llegar |

Queda un problema **no supervisado**: similaridad entre jugadores. El riesgo
de lo no supervisado es que "no se puede validar". Aquí sí se puede (sección 3).

## 3. La idea clave: una etiqueta gratis

SICS entrega un archivo **por torneo** (Apertura, Clausura, Intermedio). El
mismo jugador aparece dos o tres veces en la misma liga, con partidos y rivales
distintos. Eso da una etiqueta real: **"estas dos filas son la misma persona"**.

- **2.134 pares** de este tipo en las siete ligas de SICS con más de un torneo.
- **Para validar**: un buen método de similaridad debería encontrar al propio
  jugador en el otro torneo como su vecino más cercano (*top-1*).
- **Para aprender**: lo que cambia entre los dos torneos del mismo jugador es
  ruido (rival, contexto, muestra chica); lo que se mantiene es su identidad.

Protocolo: validación cruzada de 5 pliegues **agrupados por jugador** (nunca
el mismo jugador en entrenamiento y prueba), 3 semillas.

## 4. Qué se construyó

Entrada: por jugador, sus **estadísticas detalladas** ("indicadores", 10-38 por
puesto), cada una como percentil dentro de su liga y puesto. Una matriz por
proveedor y puesto: **nunca se mezcla SICS con Wyscout**.

| Pieza | Qué hace | Tecnología |
|---|---|---|
| Línea base | Coseno sobre las estadísticas | NumPy |
| PCA | Compresión lineal | scikit-learn |
| Autoencoder con máscara | Compresión no lineal que tolera huecos en los datos | Keras / TensorFlow |
| Métrica aprendida | Aprende de los pares qué estadísticas son "identidad" y cuáles "ruido" (aprendizaje de métricas) | NumPy |
| Red contrastiva | Red siamesa con pérdida InfoNCE, montada sobre la métrica | Keras / TensorFlow |
| Arquetipos | Clustering (k-means) con validación contra una referencia nula | scikit-learn |

## 5. Resultados

**Encontrarse a sí mismo en otro torneo** (*top-1*, SICS):

| | Central | Lateral | Mediocentro | Extremo | Delantero |
|---|---|---|---|---|---|
| Coseno (línea base) | 33 % | 35 % | 37 % | 37 % | 37 % |
| PCA / autoencoder (16 dim.) | 32 / 29 % | 32 / 26 % | 37 / 35 % | 35 / 32 % | 34 / 31 % |
| Métrica aprendida (lineal) | 33 % | 34 % | 41 % | 40 % | 38 % |
| Red contrastiva | 33 % | 35 % | **42 %** | **41 %** | **39 %** |

Como referencia: en el test, cada búsqueda es entre unos 12-17 candidatos
(los del mismo puesto y liga en el pliegue de prueba), así que el azar daría un
6-8 %. Los métodos multiplican el azar por cinco o seis. Las cifras solo se
comparan entre sí, con el mismo protocolo: con la liga entera como candidatos
(cientos de jugadores, como en el uso real) el top-1 baja mucho para todos.

Lecturas:

1. **Comprimir pierde identidad.** PCA y autoencoder quedan por debajo del
   coseno: lo que distingue a un jugador está en el detalle.
2. **Aprender de los pares ayuda**, sobre todo en mediocentros y extremos (+2 a
   +4 puntos).
3. **La red neuronal no supera claramente al método lineal**: ≈ +1 punto, dentro
   del ruido. La estructura que identifica a un jugador es casi lineal. Es la
   respuesta honesta del TFM a "¿ML o deep learning?": **el deep learning no
   gana por defecto**. Con más datos (de ~3.100 a ~4.300 pares) la ventaja de la
   red crece algo; queda como indicio, no como conclusión.
4. **Donde el deep learning sí gana: completar datos que faltan.** El
   autoencoder deduce estadísticas ocultas mejor que el PCA en 11 de 15 casos
   (p. ej. arqueros de Wyscout: R² 0,25 contra −0,16). No se usa para
   inventar scores: un dato deducido no es un dato medido.
5. **No hay arquetipos claros.** Los jugadores de un puesto forman un continuo
   (silueta 0,21-0,27, apenas sobre lo que da el azar). Por eso el producto
   ofrece "parecidos a X" y no etiquetas de tipo de jugador.

## 6. Cómo llega al usuario

Pestaña **Parecidos** del dashboard:

1. En el ranking se hace clic en el jugador (o se elige en la pestaña).
2. Salen los 10 más parecidos, de todas las ligas o solo de la suya, con el
   motivo: *"Duelos aéreos ganados/90 (Juego aéreo)"*.

**Parecidos en lo que el club valora.** Cada estadística pesa lo que pesa su
criterio en el perfil elegido, repartido entre las estadísticas del criterio,
igual que el score. Cambiar de perfil (central de área ↔ central de espacios)
cambia la lista.

**Hallazgo técnico de esta integración.** La métrica aprendida completa
(*whitening*, una distancia de Mahalanobis) es invariante a reescalar columnas:
**borraba en silencio los pesos del club**, y daba el mismo resultado con pesos
y sin ellos. Se sustituyó, solo cuando hay pesos, por una métrica **diagonal**
(una escala por estadística, aprendida de los mismos pares), que respeta los
pesos y mejora la búsqueda ponderada en 10 de 12 combinaciones (+1 a +5
puntos).

**Decisión automática.** En cada puesto, el dashboard usa la métrica aprendida
**solo si mejora en validación cruzada** con los datos de esa corrida, y
muestra la cifra. No hay nada fijado a mano.

**Ligero en producción.** El dashboard solo usa NumPy. TensorFlow queda en un
grupo opcional de dependencias (`ml`), solo para los experimentos.

## 7. Límites (lo que hay que decir en cualquier presentación)

- **Se valida la identidad, no la utilidad.** Que el método reconozca al mismo
  jugador es condición necesaria, no prueba de que el cuerpo técnico vaya a
  considerar buenos sustitutos a sus parecidos. Esa validación es cualitativa,
  en las reuniones con el club.
- **Parecido no es nivel.** Dos jugadores se parecen si destacan y flaquean en
  lo mismo. Para el nivel está el ranking.
- **Entre ligas se compara el perfil relativo a cada liga**, no el nivel
  absoluto: un 85 en Serie B no es un 85 en Uruguay.
- **Wyscout tiene menos datos** (Wyscout no calcula métricas por debajo de
  400'), y su validación se basa en temporadas del export por jugador, no en
  torneos.
- **Panamá solo tiene Wyscout**; la Primera Nacional argentina es un solo
  torneo y no aporta pares de validación.

## 8. Siguiente paso

**Módulo 6 (NLP)**: informes en texto generados desde los scores, por ejemplo
"por qué estos 10 se parecen a nuestro central". Está decidido sumarlo; falta
elegir el modelo (API externa o local) y el formato. Regla fija: el modelo
redacta, **no pone números** que no salgan del sistema.

## 9. Reproducir

| Qué | Comando o ruta |
|---|---|
| Experimentos completos (~70 min) | `uv run --group ml python -m uc_scout.ml.experimento` |
| Resultados | `analysis/ML_resultados/` |
| Código | `src/uc_scout/ml/` |
| Tests | `uv run pytest tests/test_ml_metrica.py` |
