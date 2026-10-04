"""Componente de ML del TFM (§1, §5.20). Opción B en curso: embeddings de
jugador, arquetipos por clustering y búsqueda por similaridad.

Línea base clásica (PCA + k-means + coseno) sobre el vector de scores por
criterio. El modelo neuronal (autoencoder) se medirá contra esta base con las
mismas métricas de validación (`arquetipos.validar`).

Reglas que heredan del diseño:
  · un proveedor por matriz: nunca se mezclan (§5.2);
  · un puesto por matriz: el grupo de comparación es el puesto (§5.19);
  · solo criterios que el proveedor mide: un `no_mide` no es un cero (§5.16).
"""
