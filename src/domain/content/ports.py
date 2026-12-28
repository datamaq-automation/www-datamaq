"""src/domain/content/ports.py — Puertos para leer data/ y convertir sus textos."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from abc import ABC, abstractmethod


class DatosGateway(ABC):
    """Archivos de data/. Las rutas son relativas a esa carpeta, por ejemplo `config/brand.yaml`."""

    @abstractmethod
    def leer(self, ruta: str) -> dict[str, object]:
        """Contenido estructurado de un archivo; vacío si el archivo lo está. Si no es válido, DatosIlegiblesError."""
        raise NotImplementedError

    @abstractmethod
    def leer_texto(self, ruta: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def existe(self, ruta: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def carpetas(self, ruta: str) -> list[str]:
        """Nombres de las subcarpetas, en orden. Vacío si la ruta no existe."""
        raise NotImplementedError


class HtmlGateway(ABC):
    """Convierte un texto con formato en HTML seguro."""

    @abstractmethod
    def to_html(self, text: str, titulos_desde: int | None = None) -> str:
        """`titulos_desde`: nivel del primer título cuando la página ya tiene los de arriba."""
        raise NotImplementedError
