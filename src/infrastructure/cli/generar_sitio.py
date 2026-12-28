"""src/infrastructure/cli/generar_sitio.py — CLI para generar el sitio estático en public/."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import sys

from src.infrastructure.plantillas.generador import generar_sitio_publico
from src.infrastructure.settings.config import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)


def main() -> int:
    """Genera los archivos estáticos en public/ y reporta la cantidad generada."""
    generados = generar_sitio_publico()
    logger.info("Sitio estático generado en %s (%d archivos).", config.PUBLIC_DIR, len(generados))
    return 0


if __name__ == "__main__":
    sys.exit(main())
