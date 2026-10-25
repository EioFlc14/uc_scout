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


@registrar
class WyscoutXlsxArchivos(Fuente):
    """Export "Player stats" de Wyscout, un .xlsx por jugador (§4.4).

    El export no contiene la identidad del jugador: solo está en el nombre del
    archivo, así que el crudo lo lleva junto a las filas.

    Se buscan también en subcarpetas (una por equipo descargado). `ref` es entonces
    la ruta relativa ("Aucas/Player stats B. Carabalí.xlsx"), y la subcarpeta viaja
    con el crudo: dos jugadores distintos pueden tener el mismo nombre de archivo
    (hay un "B. Carabalí" en Barcelona y otro en Aucas).
    """
    proveedor = 'wyscout'
    medio = 'archivos'

    def __init__(self, carpeta: Path | str = RAW / 'wyscout'):
        self.carpeta = Path(carpeta)

    def _ruta(self, ref: str) -> Path:
        p = Path(ref)
        return p if p.is_file() else self.carpeta / ref

    def obtener(self, ref: str) -> dict:
        import openpyxl
        ruta = self._ruta(ref)
        ws = openpyxl.load_workbook(ruta, data_only=True, read_only=True).worksheets[0]
        sub = Path(ref).parent if not Path(ref).is_file() else Path('.')
        return {'archivo': ruta.name, 'carpeta': '' if str(sub) == '.' else sub.as_posix(),
                'filas': [list(r) for r in ws.iter_rows(values_only=True)]}

    def listar(self) -> list[str]:
        return sorted(p.relative_to(self.carpeta).as_posix() for p in self.carpeta.rglob('*.xlsx')
                      if not p.name.startswith(('~$', '.~lock')))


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
