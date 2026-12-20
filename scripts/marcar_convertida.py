#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Marca una consulta como convertida en trabajo (presupuesto aceptado, orden o factura).

Una consulta convertida se conserva 10 años (CCyC art. 328) en lugar de anonimizarse a los 24 meses.
Se identifica por el id del lead o por el correo con el que escribió. Imprime solo la cantidad marcada.

  python3 scripts/marcar_convertida.py --id <id-del-lead>
  python3 scripts/marcar_convertida.py --email cliente@empresa.com.ar [--fecha 2026-12-20]

Hacelo antes de que la consulta cumpla 24 meses: una consulta ya anonimizada no se puede marcar.
"""

import argparse
import asyncio
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.infrastructure.composicion.leads import get_lead_repository  # noqa: E402


async def _correr(cuando: datetime, lead_id: str | None, email: str | None) -> int:
    marcadas = await get_lead_repository().marcar_convertida(cuando, lead_id=lead_id, email=email)
    print(f"marcar_convertida: consultas marcadas={marcadas}")
    return 0 if marcadas else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Marca una consulta como convertida en trabajo.")
    parser.add_argument("--id", dest="lead_id", help="id del lead")
    parser.add_argument("--email", help="correo del lead")
    parser.add_argument("--fecha", help="fecha de la conversión, AAAA-MM-DD (por defecto, ahora)")
    args = parser.parse_args(argv)
    if not args.lead_id and not args.email:
        parser.error("indicá --id o --email")
    cuando = datetime.fromisoformat(args.fecha) if args.fecha else datetime.utcnow()
    return asyncio.run(_correr(cuando, args.lead_id, args.email))


if __name__ == "__main__":
    raise SystemExit(main())
