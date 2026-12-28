"""src/infrastructure/cli/marcar_convertida.py — Marca una consulta como convertida en trabajo."""
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Presupuesto aceptado, orden o factura: la consulta se conserva 10 años (CCyC art. 328) en lugar de
# anonimizarse a los 24 meses. Se identifica por el id del lead o por el correo con el que escribió.
# Registra solo la cantidad marcada y sale con código 1 si no marcó ninguna.
#
#   python3 -m src.infrastructure.cli.marcar_convertida --id <id-del-lead>
#   python3 -m src.infrastructure.cli.marcar_convertida --email cliente@empresa.com.ar [--fecha 2026-12-20]
#
# Hacelo antes de que la consulta cumpla 24 meses: una ya anonimizada no se puede marcar.

import argparse
import asyncio
from datetime import UTC, datetime

from src.infrastructure.composicion.leads import cerrar_persistencia, get_lead_repository
from src.infrastructure.settings.config import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)


async def _correr(cuando: datetime, lead_id: str | None, email: str | None) -> int:
    try:
        marcadas = await get_lead_repository().marcar_convertida(cuando, lead_id=lead_id, email=email)
    finally:
        await cerrar_persistencia()
    logger.info("marcar_convertida: consultas marcadas=%s", marcadas)
    return 0 if marcadas else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Marca una consulta como convertida en trabajo.")
    parser.add_argument("--id", dest="lead_id", help="id del lead")
    parser.add_argument("--email", help="correo del lead")
    parser.add_argument("--fecha", help="fecha de la conversión, AAAA-MM-DD (por defecto, ahora)")
    args = parser.parse_args(argv)
    if not args.lead_id and not args.email:
        parser.error("indicá --id o --email")
    cuando = datetime.fromisoformat(args.fecha) if args.fecha else datetime.now(UTC)
    return asyncio.run(_correr(cuando, args.lead_id, args.email))


if __name__ == "__main__":
    raise SystemExit(main())
