# UC Scout

Sistema de scouting por datos para CD Universidad Católica (Quito). Mide a cada
jugador contra el perfil que el club define para su puesto y lo muestra en un
dashboard. Cómo funciona, en `docs/` (empezar por `docs/Componente_IA.md`).

## 1. Instalar

Solo hace falta **uv**. uv instala por su cuenta la versión de Python correcta
(3.12) y todas las librerías: no hay que instalar Python aparte.

**Instalar uv** (una vez):

| Sistema | Comando |
|---|---|
| Windows (PowerShell) | `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` |
| macOS / Linux | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |

Cerrar y abrir la terminal, y comprobar con `uv --version`.

**Bajar el proyecto e instalar dependencias:** en GitHub, botón **Code →
Download ZIP**. Descomprimir, abrir una terminal en la carpeta descomprimida
(`uc_scout-main`) y correr:

```bash
uv sync
```

## 2. Poner los datos

Los datos de los proveedores **no vienen en el ZIP** (son licenciados). Se bajan
de la carpeta compartida de Drive y se copian en estas carpetas, que ya existen
vacías:

```
data/raw/sics/           CSV de temporada de SICS:   sics_temporada_<LIGA>_<temporada>_completa.csv
data/raw/wyscout_liga/   export de liga de Wyscout:  wyscout_liga_<LIGA>_<temporada>_<fecha>_v1.xlsx
```

El nombre del archivo importa: de él salen la liga y la temporada. Ejemplos:
`sics_temporada_LIGAPRO-SERIE-A_2026_completa.csv`,
`wyscout_liga_ECUADOR-SERIE-A_2026_2026-12-04_v1.xlsx`. Las claves de liga
válidas de Wyscout están en `config/export_wyscout_liga.yaml` (sección `ligas`).

## 3. Correr

```bash
uv run python -m uc_scout.pipeline                  # calcula los scores (~3 min) → data/processed/
uv run streamlit run src/uc_scout/app/app.py        # abre el dashboard en http://localhost:8501
```

El pipeline se vuelve a correr cada vez que cambian los datos o la configuración.
El dashboard tiene cinco pestañas: Ranking, Ficha del jugador, Parecidos,
Cobertura y Configuración.

## 4. Opcional

| Qué | Comando |
|---|---|
| Tests | `uv run pytest` |
| Experimentos de IA del TFM (instala TensorFlow; ~70 min) | `uv sync --group ml` y luego `uv run --group ml python -m uc_scout.ml.experimento` → `docs/ML_resultados/` |

## Qué se puede cambiar sin tocar código

Todo en `config/`, en archivos de texto (YAML):

| Archivo | Qué |
|---|---|
| `perfiles.yaml` | Pesos de cada criterio en cada perfil |
| `pesos_contexto.yaml` | Peso de cada liga (también editable desde la pestaña Configuración) |
| `mapeo_*.yaml`, `indicadores_*.yaml` | Qué estadísticas miden cada criterio, por proveedor |
| `puestos.yaml` | Posición del proveedor → puesto del club |

Después de editar, volver a correr el pipeline.
