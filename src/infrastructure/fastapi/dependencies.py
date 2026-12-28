"""src/infrastructure/fastapi/dependencies.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from fastapi import HTTPException
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

from src.application.content.dtos.content_dto import ContenidoModel
from src.application.content.use_cases.data_service import DataService
from src.application.seo.dtos.seo_dto import LandingContentModel, PlantillasGeoModel
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.composicion.leads import get_lead_repository as get_lead_repository
from src.infrastructure.composicion.leads import get_notification_gateway as get_notification_gateway
from src.infrastructure.composicion.leads import get_outbox_processor as get_outbox_processor
from src.infrastructure.plantillas.motor import get_static_version as get_static_version
from src.infrastructure.plantillas.motor import leer_pagina_publica
from src.infrastructure.settings.config import config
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


# --- Configuración del Servicio de Datos ---
data_service = crear_data_service()


def respuesta_publica(ruta_web: str, status_code: int = 200, media_type: str = "text/html; charset=utf-8") -> Response:
    """Sirve una página estática pre-generada desde public/."""
    contenido = leer_pagina_publica(ruta_web)
    if contenido is None:
        raise HTTPException(status_code=404, detail="Página no encontrada")
    return HTMLResponse(content=contenido, status_code=status_code, media_type=media_type)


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
