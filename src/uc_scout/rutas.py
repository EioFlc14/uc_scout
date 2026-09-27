"""Rutas del repositorio. Un solo sitio para no repetirlas por el código."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DATA = RAIZ / 'data'
RAW = DATA / 'raw'
INTERIM = DATA / 'interim'
PROCESSED = DATA / 'processed'
CONFIG = RAIZ / 'config'
