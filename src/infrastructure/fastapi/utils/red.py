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


def ip_recortada(ip: str) -> str:
    """Para el registro: la red (`/24` en IPv4, `/48` en IPv6), que muestra un abuso sin señalar a una persona."""
    try:
        direccion = ipaddress.ip_address(ip)
    except ValueError:
        return "desconocida"
    if isinstance(direccion, ipaddress.IPv6Address) and direccion.ipv4_mapped:
        direccion = direccion.ipv4_mapped
    return str(ipaddress.ip_network((direccion, 24 if direccion.version == 4 else 48), strict=False))
