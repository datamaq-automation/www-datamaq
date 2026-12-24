# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actualiza data/config/cloudflare_ips.yaml desde las listas publicadas por Cloudflare.

La app confía en ``CF-Connecting-IP`` solo si la conexión viene de uno de estos rangos
(datamaq#228). Si la lista queda vieja y Cloudflare suma un rango, los usuarios que
entren por ese rango volverían a compartir el balde del rate limit.

Uso (desde la raíz del repo; correr en cada release)::

    python3 scripts/actualizar_rangos_cloudflare.py            # descarga, muestra el diff y escribe
    python3 scripts/actualizar_rangos_cloudflare.py --dry-run  # solo muestra el diff

Valida cada CIDR antes de escribir. Si una descarga falla o viene vacía, no toca el archivo.
"""

from __future__ import annotations

import argparse
import ipaddress
import sys
import urllib.request
from datetime import date
from pathlib import Path

import yaml

ARCHIVO = Path("data") / "config" / "cloudflare_ips.yaml"
FUENTES: dict[str, str] = {
    "ipv4": "https://www.cloudflare.com/ips-v4",
    "ipv6": "https://www.cloudflare.com/ips-v6",
}

_ENCABEZADO = """\
# Rangos de IP de Cloudflare (datamaq#228). Con estos rangos, la app confía en
# CF-Connecting-IP solo si la conexión viene de un nodo de Cloudflare.
# Fuente: https://www.cloudflare.com/ips-v4 y https://www.cloudflare.com/ips-v6
# Se actualiza con `python3 scripts/actualizar_rangos_cloudflare.py` (en cada release).
# tests/unit/test_rangos_cloudflare.py falla si `actualizado` tiene más de 180 días.
"""


def descargar(url: str) -> list[str]:
    """CIDR publicados en `url`, validados. Lanza ValueError si la lista viene vacía o es inválida."""
    pedido = urllib.request.Request(url, headers={"User-Agent": "datamaq-www-actualizar-rangos"})
    with urllib.request.urlopen(pedido, timeout=20) as respuesta:  # noqa: S310 (URL fija de Cloudflare)
        texto: str = respuesta.read().decode("utf-8")
    cidrs = [linea.strip() for linea in texto.splitlines() if linea.strip()]
    if not cidrs:
        raise ValueError(f"{url} devolvió una lista vacía")
    for cidr in cidrs:
        ipaddress.ip_network(cidr)  # ValueError si no es un CIDR válido
    return cidrs


def leer_actual(archivo: Path) -> dict[str, list[str]]:
    if not archivo.is_file():
        return {"ipv4": [], "ipv6": []}
    datos: dict[str, list[str]] = yaml.safe_load(archivo.read_text(encoding="utf-8")) or {}
    return {clave: list(datos.get(clave, [])) for clave in FUENTES}


def diff_legible(actual: dict[str, list[str]], nuevo: dict[str, list[str]]) -> list[str]:
    lineas: list[str] = []
    for clave in FUENTES:
        for cidr in sorted(set(nuevo[clave]) - set(actual[clave])):
            lineas.append(f"+ {clave}: {cidr}")
        for cidr in sorted(set(actual[clave]) - set(nuevo[clave])):
            lineas.append(f"- {clave}: {cidr}")
    return lineas


def renderizar(nuevo: dict[str, list[str]], hoy: date) -> str:
    partes = [_ENCABEZADO, f'actualizado: "{hoy.isoformat()}"\n']
    for clave in FUENTES:
        partes.append(f"\n{clave}:\n")
        partes.extend(f'  - "{cidr}"\n' for cidr in nuevo[clave])
    return "".join(partes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else None)
    parser.add_argument("--dry-run", action="store_true", help="muestra el diff sin escribir")
    args = parser.parse_args(argv)

    nuevo = {clave: descargar(url) for clave, url in FUENTES.items()}
    actual = leer_actual(ARCHIVO)
    cambios = diff_legible(actual, nuevo)
    print("\n".join(cambios) if cambios else "Sin cambios en los rangos de Cloudflare.")
    if args.dry_run:
        return 0
    ARCHIVO.write_text(renderizar(nuevo, date.today()), encoding="utf-8")
    print(f"Escrito {ARCHIVO} ({len(nuevo['ipv4'])} IPv4, {len(nuevo['ipv6'])} IPv6).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
