"""src/infrastructure/fastapi/middleware.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
import time
import uuid
from collections import defaultdict
from urllib.parse import urlunsplit

from fastapi import Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.middleware.base import RequestResponseEndpoint

from src.infrastructure.fastapi.csp import build_csp
from src.infrastructure.fastapi.utils.red import es_nodo_cloudflare
from src.infrastructure.plantillas.urls_seo import destino_redireccion
from src.infrastructure.settings.config import config

logger = logging.getLogger(config.LOGGER_NAME)

# --- Request ID ---


async def request_id_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """Genera o propaga X-Request-ID para correlacionar logs."""
    request_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:12]}"
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# --- Rate Limiting (in-memory, single-process) ---

_rate_store: dict[str, list[float]] = defaultdict(list)

CONTACT_RATE_LIMIT_PATHS: set[str] = {
    "/api/v1/contact",
    "/api/v1/events/whatsapp-click",
    "/api/v1/events/direct-contact",
}


def excede_limite(clave: str, maximo: int, ventana_s: float) -> bool:
    """Anota un pedido de `clave`; True si en la ventana ya se llegó al máximo."""
    ahora = time.time()
    _rate_store[clave] = [t for t in _rate_store[clave] if t > ahora - ventana_s]
    if len(_rate_store[clave]) >= maximo:
        return True
    _rate_store[clave].append(ahora)
    return False


def devolver_cupo(clave: str) -> None:
    """Borra el último pedido anotado de `clave`: no se llegó a hacer."""
    if _rate_store[clave]:
        _rate_store[clave].pop()


def get_client_ip(request: Request) -> str:
    """
    IP real del cliente (datamaq#228). Nunca confía en headers de un peer cualquiera.

    1. Peer de confianza (`config.TRUSTED_PROXIES`, por defecto loopback: Nginx sin
       proxy-headers en uvicorn): `CF-Connecting-IP`, después el primer valor de
       `X-Forwarded-For` y por último el peer.
    2. Peer dentro de los rangos publicados de Cloudflare: `CF-Connecting-IP`. Pasa
       cuando uvicorn corre con proxy-headers y reescribe `request.client` con el nodo
       de Cloudflare: sin este paso, todos los usuarios de un mismo PoP compartirían el
       balde del rate limit. Cloudflare reemplaza el `CF-Connecting-IP` que mande el
       cliente, y no se puede abrir una conexión TCP desde una IP de Cloudflare.
    3. Cualquier otro peer: su propia IP (conexión directa al origen, sin pasar por CF).
    """
    peer = request.client.host if request.client else "unknown"
    cf_ip = (request.headers.get("cf-connecting-ip") or "").strip()
    if peer in config.TRUSTED_PROXIES:
        if cf_ip:
            return cf_ip
        xff = request.headers.get("x-forwarded-for")
        if xff and xff.strip():
            first_ip = xff.split(",")[0].strip()
            if first_ip:
                return first_ip
        return peer
    if cf_ip and es_nodo_cloudflare(peer):
        return cf_ip
    return peer


async def rate_limit_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """Rate-limiting para los endpoints POST de contacto y captación de leads."""
    normalized_path = request.url.path.rstrip("/")
    if request.method == "POST" and (
        request.url.path in CONTACT_RATE_LIMIT_PATHS or normalized_path in CONTACT_RATE_LIMIT_PATHS
    ):
        client_ip = get_client_ip(request)
        if excede_limite(client_ip, config.RATE_LIMIT_MAX_REQUESTS, config.RATE_LIMIT_WINDOW_SECONDS):
            return JSONResponse(
                status_code=429,
                content={"detail": "Demasiadas solicitudes. Intente nuevamente en un minuto."},
                headers={"Retry-After": str(config.RATE_LIMIT_WINDOW_SECONDS)},
            )

    return await call_next(request)


# --- Noindex (staging) ---


async def noindex_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """En staging (config.NOINDEX_ALL o config.IS_STAGING) marca todas las respuestas como no indexables."""
    response = await call_next(request)
    if config.NOINDEX_ALL or config.IS_STAGING:
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


# --- Canonical Redirect ---


def _canonical_parts(request: Request) -> tuple[str, str, str]:
    """
    Devuelve la versión canónica (scheme, host, path) para la request.

    Reglas:
      - HTTPS cuando el reverse proxy indica HTTP (vía X-Forwarded-Proto).
      - Sin prefijo www.
      - Sin trailing slash, salvo que el path sea '/'.
    """
    scheme = request.url.scheme
    host = request.url.hostname or ""
    path = request.url.path

    # Detectar HTTPS a través del reverse proxy. Si el proxy ya redirige HTTP→HTTPS
    # y no envía este header, no forzamos redirección para evitar loops.
    forwarded_proto = request.headers.get("x-forwarded-proto")
    if forwarded_proto and forwarded_proto.lower() == "http":
        scheme = "https"

    # Normalizar www → dominio raíz
    if host.startswith("www."):
        host = host[4:]

    # Normalizar trailing slash
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    return scheme, host, path


async def security_headers_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """
    Middleware que agrega cabeceras de seguridad basicas a todas las respuestas.
    """
    response = await call_next(request)
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Strict-Transport-Security", config.HSTS_HEADER)
    response.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=(), payment=()")
    # Aísla el contexto de navegación de las ventanas que abre o que lo abren (issue #102).
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    # Las og:image se pueden embeber desde otros orígenes (vistas previas en clientes web);
    # el resto del sitio queda en same-origin.
    corp = "cross-origin" if request.url.path.startswith("/static/og/") else "same-origin"
    response.headers.setdefault("Cross-Origin-Resource-Policy", corp)
    response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
    response.headers["X-Commit-SHA"] = config.GIT_COMMIT_SHA

    # Mitigación de fingerprinting: eliminar cabeceras de servidor si existieran
    if "server" in response.headers:
        del response.headers["server"]
    if "x-powered-by" in response.headers:
        del response.headers["x-powered-by"]
    if "text/html" in response.headers.get("content-type", ""):
        telemetry_hosts = tuple(h for h in (config.TELEMETRY_API_URL, config.TELEMETRY_WS_URL) if h)
        try:
            response.headers.setdefault(
                "Content-Security-Policy",
                build_csp(
                    telemetry_hosts,
                    environment=config.ENVIRONMENT,
                    chatwoot_base_url=config.CHATWOOT_BASE_URL if config.CHATWOOT_ENABLED else None,
                ),
            )
            logger.debug(
                "Content-Security-Policy header set",
                {
                    "csp": response.headers.get("Content-Security-Policy"),
                    "telemetry_connect": " ".join(telemetry_hosts),
                },
            )
        except Exception:
            logger.exception("Failed to set Content-Security-Policy header")
    return response


# Archivo de verificación de Search Console: su nombre con .html lo fija Google.
_HTML_CON_RUTA_PROPIA = frozenset({"/google1be4ebe73ffd0291.html"})


def _destino_final(path: str) -> str:
    """Aplica en el mismo salto la quita de .html y el mapa de redirecciones.

    Así http://www.…/industria/energia.html/ va directo a /industria/energia, sin
    una cadena de 308 → 301.
    """
    if path.startswith("/api") or path in _HTML_CON_RUTA_PROPIA:
        return path
    from src.infrastructure.fastapi.dependencies import data_service

    redirects = data_service.get_redirects()
    if path.startswith("/static"):
        return redirects.get(path, path)
    return destino_redireccion(path, redirects) or path


async def canonical_redirect_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """
    Middleware que redirige a la URL canónica en un solo salto cuando sea necesario
    (301 en GET/HEAD, 308 en el resto de los métodos).

    No redirige peticiones a archivos estáticos ni a la API por motivos de trailing
    slash; sí normaliza scheme/host para todo el tráfico.
    """
    scheme, host, path = _canonical_parts(request)

    current_scheme = request.url.scheme
    current_host = request.url.hostname or ""
    current_path = request.url.path

    needs_redirect = scheme != current_scheme or host != current_host or path != current_path

    if needs_redirect:
        path = _destino_final(path)
        canonical = urlunsplit((scheme, host, path, request.url.query, ""))
        # 301 para GET/HEAD (lo que siguen los buscadores). Para otros métodos, 308:
        # un 301 convierte un POST en GET y descarta el cuerpo (p. ej. un formulario).
        status_code = 301 if request.method in ("GET", "HEAD") else 308
        return RedirectResponse(url=canonical, status_code=status_code)

    return await call_next(request)


async def cache_control_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """
    Middleware que añade cabeceras Cache-Control a las páginas HTML y sitemaps XML.
    En desarrollo (config.DEBUG=True) o rutas de previsualización no añade caché.
    """
    response = await call_next(request)

    if config.DEBUG:
        return response

    path = request.url.path
    if path.startswith("/dev/preview"):
        return response

    content_type = response.headers.get("content-type", "")
    if response.status_code == 200:
        if "text/html" in content_type or "application/xml" in content_type:
            response.headers["Cache-Control"] = config.HTML_CACHE_CONTROL
        elif (
            "text/plain" in content_type and not path.startswith("/static/") and "cache-control" not in response.headers
        ):
            # robots.txt, llms*.txt y security.txt: TTL corto (antes llms*.txt salía sin Cache-Control).
            response.headers["Cache-Control"] = config.TEXT_CACHE_CONTROL

    return response
