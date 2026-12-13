"""src/infrastructure/fastapi/csp.py — Construcción declarativa del header Content-Security-Policy (CSP).
# SPDX-License-Identifier: AGPL-3.0-or-later

Centraliza la lista blanca de orígenes autorizados en un diccionario legible
para facilitar la auditoría, el mantenimiento y las pruebas unitarias por
directiva, evitando la edición manual de un string monolítico.
"""

from src.infrastructure.settings import config

_ANALYTICS_CONNECT_SRC: list[str] = [
    "https://www.google-analytics.com",
    "https://analytics.google.com",
    "https://*.google-analytics.com",
    "https://www.googletagmanager.com",
    "https://www.googleadservices.com",
    "https://googleads.g.doubleclick.net",
    "https://stats.g.doubleclick.net",
    "https://ad.doubleclick.net",
    "https://*.doubleclick.net",
    "https://www.google.com",
    "https://www.google.com.ar",
    "https://*.google.com",
    "https://*.google.com.ar",
    "https://www.clarity.ms",
    "https://scripts.clarity.ms",
    "https://*.clarity.ms",
    "https://c.clarity.ms",
    "https://c.bing.com",
    "https://*.bing.com",
    "https://cloudflareinsights.com",
    "https://challenges.cloudflare.com",
]

_DEV_CONNECT_SRC: list[str] = [
    "ws:",
    "wss:",
    "http://localhost:*",
    "http://127.0.0.1:*",
    "ws://localhost:*",
    "ws://127.0.0.1:*",
]

_PROD_WS_INFRASTRUCTURE: str = "wss://api.datamaq.com.ar"

_CSP_DIRECTIVES: dict[str, list[str]] = {
    "default-src": ["'self'"],
    "script-src": [
        "'self'",
        "'unsafe-inline'",
        "https://cdn.jsdelivr.net",
        "https://www.googletagmanager.com",
        "https://www.google-analytics.com",
        "https://www.googleadservices.com",
        "https://googleads.g.doubleclick.net",
        "https://www.google.com",
        "https://www.google.com.ar",
        "https://www.clarity.ms",
        "https://scripts.clarity.ms",
        "https://*.clarity.ms",
        "https://static.cloudflareinsights.com",
        "https://challenges.cloudflare.com",
    ],
    "style-src": ["'self'", "'unsafe-inline'", "https://cdn.jsdelivr.net"],
    "img-src": [
        "'self'",
        "data:",
        "https://www.google-analytics.com",
        "https://analytics.google.com",
        "https://www.googletagmanager.com",
        "https://www.googleadservices.com",
        "https://googleads.g.doubleclick.net",
        "https://ad.doubleclick.net",
        "https://*.doubleclick.net",
        "https://www.google.com",
        "https://www.google.com.ar",
        "https://*.google.com",
        "https://*.google.com.ar",
        "https://www.clarity.ms",
        "https://*.clarity.ms",
        "https://c.clarity.ms",
        "https://c.bing.com",
        "https://*.bing.com",
    ],
    "connect-src": [
        "'self'",
        *_DEV_CONNECT_SRC,
        *_ANALYTICS_CONNECT_SRC,
    ],
    "font-src": ["'self'", "https://cdn.jsdelivr.net"],
    "frame-src": [
        "'self'",
        "https://www.clarity.ms",
        "https://*.clarity.ms",
        "https://challenges.cloudflare.com",
    ],
    # Directivas de navegación: no heredan de default-src (MDN, OWASP CSP Cheat
    # Sheet), por eso se declaran explícitas (issue #102).
    "object-src": ["'none'"],
    "base-uri": ["'self'"],
    "form-action": ["'self'"],
    # Equivale al X-Frame-Options: SAMEORIGIN que publica Nginx en producción.
    "frame-ancestors": ["'self'"],
    "report-uri": ["/csp-report"],
}


def _is_dev_host(host: str) -> bool:
    return any(dev in host for dev in ("localhost", "127.0.0.1")) or host in ("ws:", "wss:")


def _resolve_connect_sources(telemetry_hosts: tuple[str, ...], is_prod: bool) -> list[str]:
    if is_prod:
        sources: list[str] = ["'self'", _PROD_WS_INFRASTRUCTURE, *_ANALYTICS_CONNECT_SRC]
        for host in telemetry_hosts:
            if not _is_dev_host(host) and host not in sources:
                sources.append(host)
        return sources

    sources = ["'self'", *_DEV_CONNECT_SRC, *_ANALYTICS_CONNECT_SRC]
    for host in telemetry_hosts:
        if host not in sources:
            sources.append(host)
    return sources


def build_csp(telemetry_hosts: tuple[str, ...] = (), environment: str | None = None) -> str:
    """Construye el header Content-Security-Policy.

    En producción/staging: purga estrictamente orígenes de desarrollo (localhost, 127.0.0.1)
    y comodines abiertos (ws:, wss:), limitando los orígenes remotos a los endpoints
    analíticos declarados y WebSockets exclusivos de la infraestructura
    (``wss://api.datamaq.com.ar``).
    En entornos que no sean producción (development, test), conserva los orígenes locales.

    ``telemetry_hosts`` son los orígenes de telemetría (API + WebSocket) que se
    añaden al final de ``connect-src``. El orden de directivas es estable y el
    resultado es determinista.
    """
    env = (environment if environment is not None else config.ENVIRONMENT).lower()
    is_prod = env in ("production", "staging")

    parts: list[str] = []
    for directive, sources in _CSP_DIRECTIVES.items():
        if directive == "connect-src":
            directive_sources = _resolve_connect_sources(telemetry_hosts, is_prod)
        else:
            directive_sources = list(sources)
        parts.append(f"{directive} {' '.join(directive_sources)}")
    return "; ".join(parts)
