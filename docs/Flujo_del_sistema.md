# UC Scout — Cómo funciona, de un partido a un ranking

## La idea en una frase

**UC Scout mide a cada jugador contra lo que el club dice que quiere en cada
puesto, y ordena a los candidatos de mejor a peor ajuste.** Ordena y prioriza;
la decisión final sigue siendo del cuerpo técnico.

Sirve para dos cosas:

1. **Mirar hacia dentro:** cómo está el plantel actual frente al perfil de cada puesto.
2. **Mirar hacia fuera:** buscar jugadores en Ecuador (Serie A y B), Colombia,
   Uruguay, Paraguay, Perú, Venezuela, Panamá y Argentina 2.ª con el mismo criterio, y ver su valor de mercado
   y su contrato.

## El punto de partida: el criterio del club

- **8 puestos**: arquero, lateral, central, mediocentro, 2.ª altura, 3.ª altura,
  extremo y delantero.
- **91 criterios** repartidos entre esos puestos. Por ejemplo, para el central:
  *duelo en la posición*, *juego aéreo*, *salida de balón*, *defensa de área*…
- **12 perfiles.** Un perfil es la importancia que el club le da a cada
  criterio. Cuatro puestos tienen dos formas de jugarse:

| Puesto | Perfil 1 | Perfil 2 |
|---|---|---|
| Central | De área: gana el duelo en su zona | De espacios: sale a cortar lejos |
| Lateral | Defensivo | Ofensivo |
| Extremo | De juego: viene por dentro | Profundo: va por velocidad |
| Delantero | De posición: referencia, de espaldas, juego aéreo | De movilidad: asocia y ataca el espacio |

> El sistema **no inventa qué es un buen central**. Usa la definición del club, y
> si el club cambia un peso, el ranking cambia sin tocar nada más.

---

## El recorrido, paso a paso

```
   ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
   │ 1. PARTIDOS  │ ──▶ │ 2. QUÉ HIZO  │ ──▶ │ 3. CONTRA    │
   │  (SICS y     │     │  CADA        │     │  QUIÉN SE    │
   │  Wyscout)    │     │  JUGADOR     │     │  COMPARA     │
   └──────────────┘     └──────────────┘     └──────────────┘
                                                    │
   ┌──────────────┐     ┌──────────────┐     ┌──────▼───────┐
   │ 6. DECISIÓN  │ ◀── │ 5. RANKING   │ ◀── │ 4. NOTA POR  │
   │  (cuerpo     │     │  POR PERFIL  │     │  CRITERIO    │
   │  técnico)    │     │  + MERCADO   │     │  (0 a 100)   │
   └──────────────┘     └──────────────┘     └──────────────┘
```

### 1. Partidos

Los datos vienen de los proveedores que el club ya usa: **SICS** y **Wyscout**.
Cada partido registra miles de acciones: pases, duelos, tiros, recuperaciones,
con su minuto y su lugar en la cancha. Hoy el sistema ya trabaja con **ligas
enteras**: todos los jugadores de cada liga, para que la comparación sea contra
la liga completa y no contra unos pocos.

**Los dos proveedores no se mezclan nunca.** El mismo jugador, en el mismo
partido, tiene 4 regates según uno y 0 según el otro, porque cada uno cuenta a su
manera. Por eso el sistema muestra los dos en paralelo, cada uno con su propio
ranking, y nunca los promedia.

### 2. Qué hizo cada jugador

Se suma la temporada de cada jugador: cuántos minutos jugó, cuántas acciones de
cada tipo hizo y con qué acierto. Todo se expresa **por cada 90 minutos**, para
que un titular y un suplente se puedan comparar.

**Protección contra la casualidad:** un jugador que jugó 80 minutos y metió el
único centro que intentó no tiene "100 % de acierto". El sistema le da menos
crédito cuanto menos jugó, y lo acerca a la media hasta que tenga minutos
suficientes para hablar por sí mismo.

### 3. Contra quién se compara

Un número suelto no dice nada. "3 duelos aéreos ganados por partido" es mucho
para un extremo y poco para un central. Por eso cada jugador se compara **solo
con los de su mismo puesto, su misma liga y su misma temporada**.

### 4. Nota por criterio, de 0 a 100

Cada criterio del club se traduce en las estadísticas que lo reflejan, y el
jugador recibe una nota de 0 a 100 frente a su grupo: **50 es el jugador
promedio; 90 es estar en el 10 % mejor.**

> Ojo: la nota es **relativa a la liga**. Un 85 en Serie B y un 85 en Uruguay no
> son el mismo nivel. Para compararlos el club define un factor por liga y por
> equipo, que se aplica a la vista y siempre declarado.

### 5. Ranking por perfil, con datos de mercado

La nota final de un jugador es la mezcla de sus notas por criterio, con **los
pesos que puso el club para ese perfil**. Cambiar de "central de área" a
"central de espacios" reordena la lista al instante.

A cada candidato se le suman sus datos de **Transfermarkt**: edad, club, valor de
mercado, contrato, agente y si está cedido. Se puede filtrar por **edad, costo y
pie dominante**.

### 6. La decisión

El sistema entrega una lista corta y bien argumentada. El cuerpo técnico, el
ojeador y la gerencia deciden.

---

## Lo que se ve en pantalla

| Pantalla | Para qué sirve |
|---|---|
| **Ranking** | La lista de jugadores de un puesto, ordenada por el perfil elegido, con filtros de edad, pie, minutos y costo. |
| **Ficha del jugador** | Por qué está donde está: su nota en cada criterio, cuánto pesa ese criterio para el club y de qué partidos sale cada número. Si está medido por los dos proveedores, se ven lado a lado. |
| **Cobertura** | Qué parte de cada perfil se puede medir con datos, y qué parte queda para el ojeador. |
| **Parecidos** | "Búscame jugadores como este": a partir de un jugador de referencia, los que tienen un perfil de criterios más parecido. |

---

## Lo que los datos no pueden ver (y lo decimos)

Hay comportamientos que **no generan ninguna acción registrada**: un central bien
coordinado con su línea, un extremo que vuelve a defender, un jugador rápido que
no toca la pelota. Las estadísticas de partido solo ven dónde está la pelota.

Esos criterios **no se rellenan con aproximaciones**. Quedan marcados como
"del ojeador" y la pantalla de cobertura dice cuánto pesan en cada perfil:

| Perfil | Parte medible con datos (SICS) |
|---|---|
| Delantero de posición | 95 % |
| Mediocentro | 88 % |
| Central de área | 83 % |
| Lateral ofensivo | 73 % |
| Extremo de juego | 68 % |
| **Extremo profundo** | **45 %** |

El caso del **extremo profundo** es el más claro: el club lo define sobre todo por
la **velocidad**, y la velocidad no la registra ningún proveedor de eventos. Para
eso hace falta un producto de seguimiento de jugadores (tracking), como
SkillCorner.

---

## Inteligencia artificial: "jugadores parecidos"

Además del ranking, el sistema aprende de los datos qué **tipos de jugador**
existen en cada puesto, sin que nadie se los diga, y permite buscar **jugadores
parecidos a uno de referencia**: *"tráeme centrales como el que tenemos, pero en
Uruguay y por debajo de X dólares"*.

Una garantía importante: **si en los datos no hay tipos de jugador claros, el
sistema lo dice y no se los inventa.**

---

## Dónde estamos hoy

| | Estado |
|---|---|
| Criterios y perfiles del club cargados | ✅ Listo |
| Lectura de datos de SICS y Wyscout | ✅ Listo, comprobado contra las propias planillas de SICS; también el export de liga entera de Wyscout |
| Notas por criterio y ranking por perfil | ✅ Listo |
| Pantallas (ranking, ficha, cobertura, parecidos) | ✅ Listo |
| Datos de mercado de Transfermarkt | ✅ Listo, probado con jugadores de la Cato |
| Comparación entre ligas | ✅ Listo, con los factores del club (2026-11-28) |
| **Datos reales de temporada** | ✅ **Las nueve ligas del club, al 2026-12-04.** SICS: ocho ligas (todas menos Panamá, que SICS no cubre), unos 4.500 jugadores puntuados. Wyscout: las nueve, unos 3.600 jugadores puntuados (Wyscout no da métricas a quien jugó menos de 400 minutos) |
| Partidos con coordenadas (JSON de SICS) | ✖ No se esperan. Los criterios de zona y secuencia se quedan sin dato en SICS |
| Informe del plantel de la Cato para el cuerpo técnico | ✅ Usado en las sesiones (el Excel ya no está en el repositorio; queda en git) |

> **Los números ya son reales.** La liga simulada queda solo para pruebas y lleva su
> aviso en pantalla.

---

## Lo que ya respondió el club

- **Factores de liga** (2026-11-28): las nueve ligas tienen su peso, y solo esas
  nueve entran al sistema.
- **Posiciones** (2026-11-28): confirmadas las traducciones dudosas.
- **Extremo profundo**: se ofrece con los datos que hay, mostrando qué parte del
  perfil se mide.
- **No se contrata SkillCorner, no se esperan los JSON de SICS y no se piden
  jugadores de referencia**: la validación es la revisión continua con el cuerpo
  técnico.

**La primera prueba de fuego:** mostrarle al cuerpo técnico las notas de sus
propios jugadores (el informe ya está preparado). Si no coinciden con lo que ya
saben de ellos, se corrige antes de salir al mercado.
