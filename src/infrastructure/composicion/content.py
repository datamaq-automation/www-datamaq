"""src/infrastructure/composicion/content.py — Arma el servicio de contenido con los archivos de data/."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from pathlib import Path

from src.adapters.content.gateways.markdown_html import MarkdownHtmlGateway
from src.adapters.content.gateways.yaml_datos import YamlDatosGateway
from src.application.content.use_cases.data_service import DataService
from src.infrastructure.settings.config import config


def crear_data_service(data_dir: str | Path | None = None) -> DataService:
    """`data_dir`: otra carpeta en lugar de DATA_DIR."""
    carpeta = data_dir or config.DATA_DIR
    return DataService(YamlDatosGateway(carpeta), MarkdownHtmlGateway())
