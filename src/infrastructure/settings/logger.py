"""src/infrastructure/settings/logger.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
import sys

COLORS = {
    "DEBUG": "\033[36m",
    "INFO": "\033[92m",
    "WARNING": "\033[93m",
    "ERROR": "\033[91m",
    "CRITICAL": "\033[91m",
    "RESET": "\033[0m",
}


class ColorFormatter(logging.Formatter):
    """Formatter con colores ANSI para terminal interactiva."""

    def format(self, record: logging.LogRecord) -> str:
        record.levelname = f"{COLORS.get(record.levelname, COLORS['RESET'])}{record.levelname}{COLORS['RESET']}"
        return super().format(record)


class PlainFormatter(logging.Formatter):
    """Formatter sin ANSI para journald/logs en producción."""


# A nivel INFO registran la dirección completa de cada pedido, y algunas llevan una clave.
for _cliente_http in ("httpx", "httpcore"):
    logging.getLogger(_cliente_http).setLevel(logging.WARNING)


def setup_logger(name: str = "app", debug: bool = False) -> logging.Logger:
    l = logging.getLogger(name)
    l.setLevel(logging.DEBUG if debug else logging.INFO)

    if not l.handlers:
        h = logging.StreamHandler(sys.stdout)
        is_tty = hasattr(sys.stdout, "isatty") and sys.stdout.isatty()
        if is_tty:
            h.setFormatter(
                ColorFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%Y-%m-%dT%H:%M:%S")
            )
        else:
            h.setFormatter(
                PlainFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%Y-%m-%dT%H:%M:%S")
            )
        l.addHandler(h)

    return l
