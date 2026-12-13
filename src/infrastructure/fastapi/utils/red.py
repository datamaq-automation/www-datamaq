"""src/infrastructure/fastapi/utils/red.py — Rangos de red de confianza (datamaq#228)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import ipaddress
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_RUTA_CLOUDFLARE = Path("data") / "config" / "cloudflare_ips.yaml"

Red = ipaddress.IPv4Network | ipaddress.IPv6Network


@lru_cache(maxsize=1)
def rangos_cloudflare() -> tuple[Red, ...]:
    """Rangos publicados de Cloudflare, de data/config/cloudflare_ips.yaml."""
    with open(_RUTA_CLOUDFLARE, encoding="utf-8") as f:
        datos: dict[str, Any] = yaml.safe_load(f) or {}
    cidrs: list[str] = [*datos.get("ipv4", []), *datos.get("ipv6", [])]
    return tuple(ipaddress.ip_network(cidr) for cidr in cidrs)


def es_nodo_cloudflare(ip: str) -> bool:
    """True si `ip` pertenece a un rango publicado de Cloudflare. Una IP inválida da False."""
    try:
        direccion = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(direccion in red for red in rangos_cloudflare() if red.version == direccion.version)
