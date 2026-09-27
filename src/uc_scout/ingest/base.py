"""Interfaz única de ingesta: obtener(proveedor, ref) → datos crudos (§5.8).

Dos ejes independientes: el proveedor (sics, wyscout, …) y el medio (archivos,
api). Cada combinación es una clase registrada; el resto del pipeline solo llama
a `obtener` y no sabe de dónde salió el dato.
"""
from abc import ABC, abstractmethod
from typing import Any

_REGISTRO: dict[tuple[str, str], type['Fuente']] = {}


class Fuente(ABC):
    proveedor: str
    medio: str

    @abstractmethod
    def obtener(self, ref: str) -> Any:
        """Devuelve el dato crudo de `ref` (partido o jugador), sin transformar."""

    @abstractmethod
    def listar(self) -> list[str]:
        """Las refs disponibles en esta fuente."""


def registrar(cls: type[Fuente]) -> type[Fuente]:
    _REGISTRO[(cls.proveedor, cls.medio)] = cls
    return cls


def fuente(proveedor: str, medio: str = 'archivos', **kwargs) -> Fuente:
    try:
        return _REGISTRO[(proveedor, medio)](**kwargs)
    except KeyError:
        disponibles = ', '.join(f'{p}/{m}' for p, m in sorted(_REGISTRO))
        raise ValueError(f'No hay fuente {proveedor}/{medio}. Disponibles: {disponibles}') from None


def obtener(proveedor: str, ref: str, medio: str = 'archivos', **kwargs) -> Any:
    return fuente(proveedor, medio, **kwargs).obtener(ref)
