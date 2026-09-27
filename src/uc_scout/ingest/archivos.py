"""Medio `archivos`: carpeta de exports descargados a mano (§5.8). Hoy, todo."""
import json
from pathlib import Path

from uc_scout.ingest.base import Fuente, registrar
from uc_scout.rutas import RAW


@registrar
class SicsJsonArchivos(Fuente):
    """JSON de eventing de SICS, un archivo por partido (§4.1).

    `ref` es una ruta a un .json o el nombre de un archivo dentro de la carpeta
    (por defecto data/raw/sics/).
    """
    proveedor = 'sics'
    medio = 'archivos'

    def __init__(self, carpeta: Path | str = RAW / 'sics'):
        self.carpeta = Path(carpeta)

    def _ruta(self, ref: str) -> Path:
        p = Path(ref)
        return p if p.is_file() else self.carpeta / ref

    def obtener(self, ref: str) -> dict:
        with open(self._ruta(ref), encoding='utf-8') as f:
            return json.load(f)

    def listar(self) -> list[str]:
        return sorted(p.name for p in self.carpeta.glob('*.json'))
