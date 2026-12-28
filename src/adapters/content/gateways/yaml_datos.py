"""src/adapters/content/gateways/yaml_datos.py — Lee data/ desde archivos YAML y de texto."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from pathlib import Path

import yaml

from src.domain.common.exceptions import DatosIlegiblesError
from src.domain.content.ports import DatosGateway


class YamlDatosGateway(DatosGateway):
    def __init__(self, carpeta: str | Path) -> None:
        self._carpeta = Path(carpeta)

    def leer(self, ruta: str) -> dict[str, object]:
        with (self._carpeta / ruta).open(encoding="utf-8") as archivo:
            try:
                return yaml.safe_load(archivo) or {}
            except yaml.YAMLError as error:
                raise DatosIlegiblesError(f"{ruta}: {error}") from error

    def leer_texto(self, ruta: str) -> str:
        return (self._carpeta / ruta).read_text(encoding="utf-8")

    def existe(self, ruta: str) -> bool:
        return (self._carpeta / ruta).exists()

    def carpetas(self, ruta: str) -> list[str]:
        carpeta = self._carpeta / ruta
        return sorted(hija.name for hija in carpeta.iterdir() if hija.is_dir()) if carpeta.exists() else []
