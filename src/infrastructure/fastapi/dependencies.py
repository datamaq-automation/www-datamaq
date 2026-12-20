"""src/infrastructure/fastapi/dependencies.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib
import os
import time
from datetime import datetime
from typing import Any, cast
from urllib.parse import urlsplit

from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.types import Scope

from src.application.content.content_dto import ContenidoModel
from src.application.content.data_service import DataService
from src.application.seo.seo_dto import LandingContentModel, PlantillasGeoModel
from src.infrastructure.composicion.leads import get_lead_repository as get_lead_repository
from src.infrastructure.composicion.leads import get_notification_gateway as get_notification_gateway
from src.infrastructure.composicion.leads import get_outbox_processor as get_outbox_processor
from src.infrastructure.fastapi.utils.seo import canonical_url, con_version, og_raster, url_absoluta
from src.infrastructure.settings import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)

# --- Instancias compartidas ---


def _versionado(scope: Scope) -> bool:
    """True si la URL trae `v=` en la query: solo eso garantiza que la URL cambia con el contenido."""
    query = scope.get("query_string") or b""
    return any(parte.startswith(b"v=") and len(parte) > 2 for parte in bytes(query).split(b"&"))


class CachedStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        # En desarrollo desactivamos caché inmutable
        if config.DEBUG:
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        elif _versionado(scope):
            # Recursos versionados (?v=<hash>): la URL cambia con el contenido,
            # por lo que es seguro servirlos como inmutables.
            response.headers["Cache-Control"] = f"public, max-age={config.STATIC_CACHE_SECONDS}, immutable"
        else:
            # Módulos y assets sin versión (imports relativos): revalidación corta
            # con 304 vía ETag/Last-Modified para no servir archivos viejos.
            response.headers["Cache-Control"] = f"public, max-age={config.STATIC_MODULE_MAX_AGE}"
        return response


templates = Jinja2Templates(directory=config.TEMPLATES_DIR)
templates.env.trim_blocks = True
templates.env.lstrip_blocks = True
templates.env.globals = cast(dict[str, Any], templates.env.globals)  # type: ignore[assignment]

# --- Configuración del Servicio de Datos ---
data_service = DataService(data_dir=config.DATA_DIR)
_tarjetas_og = data_service.get_tarjetas_og().tarjetas
templates.env.filters["tarjeta_og"] = lambda url: _tarjetas_og.get(urlsplit(url).path)  # type: ignore[reportUnknownLambdaType]


# --- Dependencias de Datos ---
def get_contenido() -> ContenidoModel:
    return data_service.get_contenido()


def get_geografia():
    return data_service.get_geografia()


def get_industrias():
    return data_service.get_industrias()


def get_cursos_service() -> DataService:
    return data_service


def get_landing_content() -> LandingContentModel:
    return data_service.get_landing_content()


def get_plantillas_geo() -> PlantillasGeoModel:
    return data_service.get_plantillas_geo()


def get_landing_campaigns():
    return data_service.get_landing_campaigns()


# --- Configuración Jinja2 ---

# TTL (segundos) del hash de contenido cacheado de la carpeta static/.
_STATIC_VERSION_TTL_SECONDS = 60

# Caché del hash de contenido: (momento_monotónico, hash). Se recalcula al expirar
# el TTL, de modo que un deploy o cambio de archivo se refleja sin reiniciar el
# proceso (a diferencia del SHA de git cacheado al boot).
_static_version_cache: tuple[float, str] | None = None


def _hash_static_tree() -> str:
    """Calcula un hash SHA-256 del contenido y rutas de la carpeta static/."""
    digest = hashlib.sha256()
    for root, dirs, files in os.walk(config.STATIC_DIR):
        dirs.sort()
        for name in sorted(files):
            rel_path = os.path.join(root, name)
            digest.update(rel_path.encode("utf-8"))
            try:
                with open(rel_path, "rb") as handle:
                    digest.update(handle.read())
            except OSError:
                # Archivo ilegible (permisos o borrado concurrente): se omite.
                continue
    return digest.hexdigest()[:12]


def get_static_version() -> str:
    """Versión de cache-busting: timestamp en DEBUG, hash de contenido en prod."""
    global _static_version_cache
    if config.DEBUG:
        return str(int(time.time()))
    now = time.monotonic()
    if _static_version_cache is None or (now - _static_version_cache[0]) > _STATIC_VERSION_TTL_SECONDS:
        try:
            digest = _hash_static_tree()
        except Exception as e:
            logger.warning("No se pudo hashear static/. Error: %s. Usando timestamp.", e)
            digest = str(int(time.time()))
        _static_version_cache = (now, digest)
    return _static_version_cache[1]


templates.env.globals["static_version"] = get_static_version  # type: ignore[index]
templates.env.globals["config"] = config  # type: ignore[index]
templates.env.globals["settings"] = config  # type: ignore[index]
templates.env.globals["year"] = datetime.now().year
templates.env.globals["commit_sha"] = config.GIT_COMMIT_SHA
# URLs absolutas del JSON-LD con el esquema y el host de BASE_URL, como el canonical.
# `request.url_for` usa el host y el esquema del request: detrás del proxy depende de
# que uvicorn confíe en X-Forwarded-*, y el JSON-LD podría salir con http:// o el host interno.
templates.env.filters["canonica"] = canonical_url  # type: ignore[index]
# og:image y JSON-LD: rutas relativas y hosts propios sobre BASE_URL; terceros sin cambios.
templates.env.filters["absoluta"] = url_absoluta  # type: ignore[index]
templates.env.filters["og_raster"] = og_raster  # type: ignore[index]
templates.env.filters["con_version"] = con_version  # type: ignore[index]
