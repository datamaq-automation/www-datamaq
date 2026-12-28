"""src/infrastructure/plantillas/urls_seo.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from src.infrastructure.settings.config import config


def canonical_url(request_url: Any, force_https: bool = True, strip_query: bool = True) -> str:
    """
    Build a canonical URL from a request URL.

    - Forces the configured BASE_URL scheme and netloc.
    - Strips query params if requested.
    - Keeps path and fragment as-is.
    """
    url = str(request_url)
    _, _, path, query, fragment = urlsplit(url)

    # Reemplazar esquema y netloc con los configurados en BASE_URL
    base_scheme, base_netloc, _, _, _ = urlsplit(config.BASE_URL)
    scheme = base_scheme
    netloc = base_netloc

    if force_https:
        scheme = "https"
    if strip_query:
        query = ""
    return urlunsplit((scheme, netloc, path, query, fragment))


_HOSTS_PROPIOS: frozenset[str] = frozenset({"datamaq.com.ar", "www.datamaq.com.ar"})


def url_absoluta(valor: str | None) -> str:
    """URL absoluta con el esquema y el host de BASE_URL para recursos propios.

    - Ruta relativa (`/static/og.webp`) → BASE_URL + ruta.
    - URL absoluta de un host propio (datamaq.com.ar, www.) → mismo path sobre BASE_URL,
      para que www-dev no publique og:image ni JSON-LD apuntando a producción.
    - URL de un tercero → sin cambios.
    """
    if not valor:
        return ""
    partes = urlsplit(valor)
    if partes.netloc and partes.hostname not in _HOSTS_PROPIOS:
        return valor
    base = config.BASE_URL.rstrip("/")
    ruta = partes.path if partes.path.startswith("/") else f"/{partes.path}"
    consulta = f"?{partes.query}" if partes.query else ""
    return f"{base}{ruta}{consulta}"


OG_POR_DEFECTO = "/static/og/og-default.jpg"


def og_raster(valor: str | None) -> str:
    """Ruta de la og:image raster (PNG o JPEG, 1200×630) que corresponde a una og_image de data/.

    scripts/build_og_images.py genera static/og/<nombre>.png para cada SVG y
    static/og/<nombre>.jpg para cada WebP. Un PNG o JPEG se usa tal cual; cualquier
    otra cosa, un valor vacío o un raster que no existe, cae a la imagen por defecto.
    """
    if not valor:
        return OG_POR_DEFECTO
    ruta = urlsplit(valor).path
    nombre, _, extension = ruta.rpartition("/")[2].rpartition(".")
    extension = extension.lower()
    if extension in ("png", "jpg", "jpeg"):
        return valor
    raster = {"svg": f"/static/og/{nombre}.png", "webp": f"/static/og/{nombre}.jpg"}.get(extension)
    # Sin raster generado (p. ej. un curso cuya imagen propia todavía no existe): la de por
    # defecto, en vez de publicar una og:image que da 404. El test exige que toda fuente
    # existente tenga su raster.
    if raster is None or not Path(raster.lstrip("/")).is_file():
        return OG_POR_DEFECTO
    return raster


@lru_cache(maxsize=256)
def _hash_archivo(ruta: str, mtime_ns: int) -> str:
    """Primeros 12 hex del SHA-256 del archivo. `mtime_ns` invalida la caché si cambia."""
    del mtime_ns
    with open(ruta, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()[:12]


def con_version(ruta: str) -> str:
    """`/static/...` con `?v=<hash del archivo>` (cache-busting por archivo).

    Si se regenera una og:image con el mismo nombre, la URL cambia y ni el edge, ni el
    navegador, ni los scrapers sociales siguen sirviendo la vieja. Compatible con
    `Cache-Control: immutable` (D22 punto 3): la URL cambia solo si cambia el
    contenido de esa imagen. Una ruta que no es un archivo local queda igual.
    """
    local = urlsplit(ruta).path.lstrip("/")
    if not local.startswith("static/") or not Path(local).is_file():
        return ruta
    return f"{ruta}?v={_hash_archivo(local, Path(local).stat().st_mtime_ns)}"


def destino_redireccion(path: str, redirects: dict[str, str]) -> str | None:
    """Destino del 301 para una ruta sin página, o None si corresponde 404.

    La forma canónica del sitio es sin `.html`. Orden:
    1. `path` (o `path` + `.html`, la forma histórica) está en el mapa de
       data/config/redirects.yaml → su destino.
    2. `path` termina en `.html` → la misma ruta sin la extensión (o su destino
       en el mapa, si la ruta sin extensión fue retirada), siempre en un solo salto.
    """
    if path in redirects:
        return redirects[path]
    if f"{path}.html" in redirects:
        return redirects[f"{path}.html"]
    if path.endswith(".html") and len(path) > len("/.html"):
        sin_html = path.removesuffix(".html")
        return redirects.get(sin_html, sin_html)
    return None


# Parámetros de seguimiento (Ads, analítica): no cambian el contenido de la página.
_PARAMETROS_SEGUIMIENTO = ("utm_", "gclid", "gbraid", "wbraid", "fbclid", "msclkid", "gad_source", "_gl")


def query_no_canonica(query_params: Any) -> bool:
    """True si la query tiene algún parámetro que no es de seguimiento.

    Esas variantes (búsquedas internas como ?c_search=…, filtros) duplican la página
    canónica: van con `noindex, follow` para que salgan del índice sin perder enlaces.
    """
    return any(not str(clave).lower().startswith(_PARAMETROS_SEGUIMIENTO) for clave in query_params)
