"""src/infrastructure/cli/medir_contencion.py — Tasa de contención del bot, desde el registro.

Uso: journalctl -u SERVICIO --since "7 days ago" | python -m src.infrastructure.cli.medir_contencion
"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import sys

from src.application.chat.use_cases.medir_contencion import medir_contencion


def main() -> int:
    """Resume lo que llega por la entrada estándar."""
    r = medir_contencion(sys.stdin)
    lineas = [
        f"Conversaciones: {r.total}",
        f"Resueltas por el bot: {r.resueltas} (contención {r.tasa:.0%})",
        f"Derivadas a una persona: {r.derivadas}",
        f"Abandonadas sin respuesta: {r.abandonadas}",
        *(f"  {i}: {n}" for i, n in r.preguntas.items()),
    ]
    sys.stdout.write("\n".join(lineas) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
