"""Componente de ML del TFM (§1, §5.20, §7.2 punto 25). Opción B: similaridad
entre jugadores, arquetipos y embeddings, con los contenidos de los módulos 4
(scikit-learn) y 5 (deep learning con Keras) del máster.

  · matriz.py, similaridad.parecidos, arquetipos.py — línea base por criterios
    (PCA + k-means + coseno), con validación de arquetipos (silueta, nula, ARI).
  · indicadores.py — matriz jugador × indicador (10-38 columnas por puesto).
  · metrica.py — métrica lineal aprendida de los pares "mismo jugador, otro
    torneo": la señal autosupervisada, sin etiquetas del club.
  · recuperacion.py — validación: ¿la fila de un jugador encuentra su otra fila?
  · similaridad.parecidos_indicadores — lo que usa el dashboard por defecto.
  · redes.py — autoencoder con máscara y red contrastiva residual (Keras, grupo
    opcional `ml`); experimento.py los compara con sus rivales clásicos.

Reglas que heredan del diseño:
  · un proveedor por matriz: nunca se mezclan (§5.2);
  · un puesto por matriz: el grupo de comparación es el puesto (§5.19);
  · solo criterios que el proveedor mide: un `no_mide` no es un cero (§5.16);
  · lo que un modelo deduce de un hueco no vuelve nunca a un score (§5.18).
"""
