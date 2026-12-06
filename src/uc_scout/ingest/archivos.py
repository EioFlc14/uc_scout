"""Medio `archivos`: carpeta de exports descargados a mano (§5.8). Hoy, todo."""
from pathlib import Path

from uc_scout.ingest.base import Fuente, registrar
from uc_scout.rutas import RAW


@registrar
class SicsCsvArchivos(Fuente):
    """CSV de SICS por partido (§4.5). No dice de qué equipo ni de qué partido es:
    eso solo está en el nombre del archivo, que viaja con el crudo."""
    proveedor = 'sics_csv'
    medio = 'archivos'

    def __init__(self, carpeta: Path | str = RAW / 'sics'):
        self.carpeta = Path(carpeta)

    def _ruta(self, ref: str) -> Path:
        p = Path(ref)
        return p if p.is_file() else self.carpeta / ref

    def obtener(self, ref: str) -> dict:
        import csv
        ruta = self._ruta(ref)
        with open(ruta, encoding='utf-8', newline='') as f:
            return {'archivo': ruta.name, 'filas': list(csv.reader(f))}

    def listar(self) -> list[str]:
        return sorted(p.name for p in self.carpeta.glob('*.csv'))


@registrar
class WyscoutLigaArchivos(Fuente):
    """Export de liga entera de Wyscout (búsqueda avanzada): una fila por jugador con
    la temporada agregada (config/export_wyscout_liga.yaml). Carpeta aparte de la del
    export por jugador, que se recorre entera buscando planteles.
    """
    proveedor = 'wyscout_liga'
    medio = 'archivos'

    def __init__(self, carpeta: Path | str = RAW / 'wyscout_liga'):
        self.carpeta = Path(carpeta)

    def obtener(self, ref: str) -> dict:
        import openpyxl
        p = Path(ref)
        ruta = p if p.is_file() else self.carpeta / ref
        ws = openpyxl.load_workbook(ruta, data_only=True, read_only=True).worksheets[0]
        return {'archivo': ruta.name, 'filas': [list(r) for r in ws.iter_rows(values_only=True)]}

    def listar(self) -> list[str]:
        return sorted(p.name for p in self.carpeta.glob('*.xlsx') if not p.name.startswith(('~$', '.~lock')))
