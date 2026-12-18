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
from src.application.leads.notification_gateway import NotificationGateway
from src.application.seo.seo_dto import LandingContentModel, PlantillasGeoModel
from src.domain.leads.repositories import LeadRepository
from src.infrastructure.fastapi.utils.seo import canonical_url, con_version, og_raster, url_absoluta
from src.infrastructure.gateways.email_notification_gateway import EmailNotificationGateway
from src.infrastructure.persistence.mysql.lead_repository_mysql import LeadRepositorySQL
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


# --- Dependencias de Infraestructura (Repository + Gateway) ---
def get_lead_repository() -> LeadRepository:
    return LeadRepositorySQL()


from src.infrastructure.gateways.datamaq_hub_gateway import DatamaqHubGateway
from src.infrastructure.gateways.email_notification_gateway import (
    ConsoleNotificationGateway,
)
from src.infrastructure.gateways.ga4_measurement_gateway import GA4MeasurementGateway
from src.infrastructure.gateways.telegram_notification_gateway import (
    CompositeNotificationGateway,
    TelegramNotificationGateway,
)


def get_notification_gateway() -> NotificationGateway:
    active_gateways: list[NotificationGateway] = []

    if config.SMTP_USERNAME and config.SMTP_PASSWORD and config.NOTIFICATION_EMAIL:
        active_gateways.append(
            EmailNotificationGateway(
                host=config.SMTP_HOST,
                port=config.SMTP_PORT,
                username=config.SMTP_USERNAME,
                password=config.SMTP_PASSWORD,
                to_email=config.NOTIFICATION_EMAIL,
            )
        )

    if config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID:
        active_gateways.append(
            TelegramNotificationGateway(
                bot_token=config.TELEGRAM_BOT_TOKEN,
                chat_id=config.TELEGRAM_CHAT_ID,
            )
        )

    if config.GA4_MEASUREMENT_ID and config.GA4_API_SECRET and not (config.IS_STAGING or config.NOINDEX_ALL):
        active_gateways.append(
            GA4MeasurementGateway(
                measurement_id=config.GA4_MEASUREMENT_ID,
                api_secret=config.GA4_API_SECRET,
            )
        )

    if config.DATAMAQ_HUB_URL:
        active_gateways.append(
            DatamaqHubGateway(
                hub_url=config.DATAMAQ_HUB_URL,
                api_key=config.DATAMAQ_HUB_API_KEY,
            )
        )

    if not active_gateways:
        logger.info(
            "[dependencies] Ningún canal de notificación configurado (SMTP/Telegram/GA4/Hub) — "
            "usando ConsoleNotificationGateway para desarrollo local."
        )
        return ConsoleNotificationGateway()

    if len(active_gateways) == 1:
        return active_gateways[0]

    return CompositeNotificationGateway(active_gateways)


def get_outbox_processor():
    """Instancia el procesador de reintentos para alertas outbox (ISO 9001 §8.2.3)."""
    from src.application.leads.outbox_processor import OutboxNotificationProcessor

    return OutboxNotificationProcessor(
        repository=get_lead_repository(),
        notification_gateway=get_notification_gateway(),
    )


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
