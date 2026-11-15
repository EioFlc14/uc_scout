"""Redes neuronales del TFM (Keras / TensorFlow; grupo opcional `ml`).

    uv run --group ml python -m uc_scout.ml.experimento

Dos modelos, cada uno medido contra su rival clásico (§7.2 punto 25):

1. **Autoencoder con máscara** (frente a PCA). Comprime al jugador a `d`
   números y lo reconstruye. Denoising (dropout en la entrada) y pérdida solo
   sobre las celdas con dato: los huecos no enseñan nada. Su fuerte es deducir
   indicadores que faltan, donde el PCA se rompe. Nunca se usa para inventar el
   score de un criterio sin dato (§5.18): solo para que el embedding sea robusto
   a los huecos.

2. **Red contrastiva residual** (frente a la métrica lineal de `metrica.py`).
   Entrenada con InfoNCE sobre los pares "mismo jugador, otro torneo", con:
     · todos los puestos juntos (`MatrizUnion`), para tener más pares;
     · lotes de una sola liga y puesto: los negativos son rivales difíciles;
     · e = z·W[puesto] + g(z, máscara, puesto): W[puesto] arranca en el blanqueo
       lineal de ese puesto y la última capa de g en cero, así que al empezar la
       red ES la métrica lineal y solo aprende la corrección no lineal.
   Resultado: empata con la métrica lineal (§7.2 punto 25).
"""
import os

os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '3')

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import tensorflow as tf  # noqa: E402
import keras  # noqa: E402
from keras import layers, ops  # noqa: E402

from uc_scout.ml.indicadores import MatrizUnion  # noqa: E402
from uc_scout.ml.metrica import blanqueo, pares  # noqa: E402


# ---------------------------------------------------------------- autoencoder
def _perdida_mascara(yt, yp):
    n = yp.shape[-1]
    x, m = yt[:, :n], yt[:, n:]
    return ops.sum(m * (yp - x) ** 2) / ops.maximum(ops.sum(m), 1.0)


def entrenar_autoencoder(Z: np.ndarray, M: np.ndarray, d: int = 4, oculta: int = 32,
                         semilla: int = 0, epocas: int = 300):
    """Devuelve (modelo completo, codificador)."""
    keras.utils.set_random_seed(semilla)
    x = keras.Input((Z.shape[1],))
    h = layers.Dropout(0.2)(x)
    h = layers.Dense(oculta, activation='gelu', kernel_regularizer=keras.regularizers.l2(1e-4))(h)
    z = layers.Dense(d, name='z')(h)
    h = layers.Dense(oculta, activation='gelu')(z)
    y = layers.Dense(Z.shape[1])(h)
    modelo = keras.Model(x, y)
    modelo.compile(optimizer=keras.optimizers.Adam(3e-3), loss=_perdida_mascara)
    modelo.fit(Z, np.concatenate([Z, M.astype('float32')], 1), epochs=epocas, batch_size=128,
               verbose=0, validation_split=0.15,
               callbacks=[keras.callbacks.EarlyStopping(patience=20, restore_best_weights=True)])
    return modelo, keras.Model(x, z)


# ---------------------------------------------------------------- contrastiva
class ContrastivaResidual(keras.Model):
    def __init__(self, W: np.ndarray, oculta: int = 64, tau: float = 0.1):
        super().__init__()
        n = W.shape[1]
        self.W = self.add_weight(shape=W.shape, initializer=keras.initializers.Constant(W), name='W')
        self.log_tau = self.add_weight(shape=(), initializer=keras.initializers.Constant(np.log(tau)),
                                       name='log_tau')
        self.drop = layers.Dropout(0.1)
        self.h = layers.Dense(oculta, activation='gelu', kernel_regularizer=keras.regularizers.l2(1e-4))
        self.o = layers.Dense(n, kernel_initializer='zeros', bias_initializer='zeros')

    def call(self, z, f, pid, training=False):
        lin = tf.einsum('bi,bij->bj', z, tf.gather(self.W, pid))
        return tf.math.l2_normalize(lin + self.o(self.h(self.drop(f, training=training))), axis=1)


def _infonce(ea, eb, tau):
    logits = tf.matmul(ea, eb, transpose_b=True) / tau
    y = tf.range(tf.shape(logits)[0])
    ce = keras.losses.sparse_categorical_crossentropy
    return (tf.reduce_mean(ce(y, logits, from_logits=True)) +
            tf.reduce_mean(ce(y, tf.transpose(logits), from_logits=True))) / 2


def _lotes(P: np.ndarray, claves: pd.DataFrame, rng, tam: int = 64) -> list[np.ndarray]:
    """Pares agrupados por liga y puesto, sin repetir jugador dentro del lote
    (si no, el mismo jugador sería a la vez positivo y negativo)."""
    clave = (claves.liga.values[P[:, 0]] + '|' + claves.puesto.values[P[:, 0]])
    jug = claves.jugador.values
    out = []
    for k in np.unique(clave):
        vistos, actual = set(), []
        for j in rng.permutation(np.where(clave == k)[0]):
            if jug[P[j, 0]] in vistos:
                continue
            vistos.add(jug[P[j, 0]]); actual.append(j)
            if len(actual) == tam:
                out.append(actual); vistos, actual = set(), []
        if len(actual) >= 4:
            out.append(actual)
    return [P[out[t]] for t in rng.permutation(len(out))]


def entrenar_contrastiva(u: MatrizUnion, filas: np.ndarray, semilla: int = 0,
                         epocas: int = 150, paciencia: int = 15):
    """Entrena con las filas `filas` de la unión.

    Devuelve (modelo, W inicial, embeber), con `embeber(filas) → array` normalizado."""
    rng = np.random.default_rng(semilla)
    keras.utils.set_random_seed(semilla)
    Z, M, pid, c = u.Z, u.M, u.puesto_id, u.claves
    F = np.concatenate([Z, M.astype('float32'), np.eye(len(u.puestos), dtype='float32')[pid]], 1)

    jug = c.jugador.values[filas]
    uj = rng.permutation(np.unique(jug))
    val = np.isin(jug, uj[:int(0.15 * len(uj))])
    f_fit, f_val = filas[~val], filas[val]
    P_fit = f_fit[pares(c.iloc[f_fit])]
    P_val = f_val[pares(c.iloc[f_val])]

    n = Z.shape[1]
    W0 = np.zeros((len(u.puestos), n, n), 'float32')
    for k, p in enumerate(u.puestos):
        ci = u.posiciones(p)
        Pp = P_fit[pid[P_fit[:, 0]] == k]
        if len(Pp) >= 2:
            W0[k][np.ix_(ci, ci)] = blanqueo(Z[:, ci], Pp)
        else:
            W0[k][ci, ci] = 1.0
    modelo = ContrastivaResidual(W0)
    opt = keras.optimizers.Adam(1e-3)

    def emb(ix, training=False):
        return modelo(Z[ix], F[ix], pid[ix], training=training)

    @tf.function(reduce_retracing=True)
    def paso(za, fa, pa, zb, fb, pb):
        with tf.GradientTape() as t:
            perdida = _infonce(modelo(za, fa, pa, training=True), modelo(zb, fb, pb, training=True),
                               tf.exp(modelo.log_tau))
        g = t.gradient(perdida, modelo.trainable_variables)
        opt.apply_gradients(zip(g, modelo.trainable_variables))
        return perdida

    def perdida_val():
        return float(np.mean([_infonce(emb(b[:, 0]), emb(b[:, 1]), tf.exp(modelo.log_tau))
                              for b in _lotes(P_val, c, np.random.default_rng(0))]))

    mejor, pesos, sin_mejora = perdida_val(), modelo.get_weights(), 0
    for _ in range(epocas):
        for b in _lotes(P_fit, c, rng):
            a, z = b[:, 0], b[:, 1]
            paso(Z[a], F[a], pid[a], Z[z], F[z], pid[z])
        v = perdida_val()
        if v < mejor - 1e-4:
            mejor, pesos, sin_mejora = v, modelo.get_weights(), 0
        elif (sin_mejora := sin_mejora + 1) >= paciencia:
            break
    modelo.set_weights(pesos)
    return modelo, W0, lambda ix: emb(np.asarray(ix)).numpy()
