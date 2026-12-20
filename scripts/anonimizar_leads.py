#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Anonimiza las consultas cuyo plazo de conservación venció (decisión 2026-12-20, repo padre).

- No convertidas en trabajo: a los 24 meses del último contacto.
- Convertidas (`scripts/marcar_convertida.py`): a los 10 años (CCyC art. 328).

Vacía nombre, empresa, teléfono, correo, mensaje y los identificadores de clic (gclid, gbraid, wbraid,
fbclid); conserva fecha, línea, localidad, origen y UTM. Es idempotente. Imprime solo conteos.

  python3 scripts/anonimizar_leads.py --dry-run   # solo cuenta
  python3 scripts/anonimizar_leads.py             # anonimiza

Lo programa DevOps con un timer (ver CONTRIBUTING.md); no corre dentro de la app.
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.infrastructure.composicion.leads import crear_anonimizar_leads  # noqa: E402


async def _correr(dry_run: bool) -> int:
    resultado = await crear_anonimizar_leads().ejecutar(dry_run=dry_run)
    modo = "dry-run" if resultado.dry_run else "aplicado"
    print(f"anonimizar_leads ({modo}): candidatos={resultado.candidatos} anonimizados={resultado.anonimizados}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Anonimiza consultas con el plazo de conservación vencido.")
    parser.add_argument("--dry-run", action="store_true", help="solo cuenta; no modifica nada")
    args = parser.parse_args(argv)
    return asyncio.run(_correr(bool(args.dry_run)))


if __name__ == "__main__":
    raise SystemExit(main())
