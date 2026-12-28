"""src/infrastructure/cli/anonimizar_leads.py — Anonimiza las consultas con el plazo de conservación vencido."""
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Decisión del dueño, 2026-12-20 (repo padre):
# - No convertidas en trabajo: a los 24 meses del último contacto.
# - Convertidas (python3 -m src.infrastructure.cli.marcar_convertida): a los 10 años (CCyC art. 328).
# Vacía nombre, empresa, teléfono, correo, mensaje y los identificadores de clic (gclid, gbraid, wbraid,
# fbclid); conserva fecha, línea, localidad, origen y UTM. Es idempotente. Registra solo conteos.
#
#   python3 -m src.infrastructure.cli.anonimizar_leads --dry-run   # solo cuenta
#   python3 -m src.infrastructure.cli.anonimizar_leads             # anonimiza
#
# Lo programa DevOps con un timer (ver docs/referencia/conservacion-de-datos.md); no corre dentro de la app.

import argparse
import asyncio

from src.infrastructure.composicion.leads import cerrar_persistencia, crear_anonimizar_leads
from src.infrastructure.settings.config import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)


async def _correr(dry_run: bool) -> int:
    try:
        resultado = await crear_anonimizar_leads().ejecutar(dry_run=dry_run)
    finally:
        await cerrar_persistencia()
    modo = "dry-run" if resultado.dry_run else "aplicado"
    logger.info(
        "anonimizar_leads (%s): candidatos=%s anonimizados=%s", modo, resultado.candidatos, resultado.anonimizados
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Anonimiza consultas con el plazo de conservación vencido.")
    parser.add_argument("--dry-run", action="store_true", help="solo cuenta; no modifica nada")
    args = parser.parse_args(argv)
    return asyncio.run(_correr(bool(args.dry_run)))


if __name__ == "__main__":
    raise SystemExit(main())
