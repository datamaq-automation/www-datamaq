"""src/infrastructure/fastapi/app.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import contextlib
from collections.abc import AsyncIterator
from datetime import datetime, timedelta
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.exceptions import HTTPException

from src.application.content.content_dto import ContenidoModel
from src.application.leads.outbox_processor import MARGEN_ENVIO_EN_CURSO_S
from src.infrastructure.fastapi.dependencies import CachedStaticFiles, data_service, get_contenido, templates
from src.infrastructure.fastapi.metrics import metrics_middleware
from src.infrastructure.fastapi.middleware import (
    cache_control_middleware,
    canonical_redirect_middleware,
    noindex_middleware,
    rate_limit_middleware,
    request_id_middleware,
    security_headers_middleware,
)
from src.infrastructure.fastapi.utils.seo import canonical_url, destino_redireccion
from src.infrastructure.settings import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)

# --- Ciclo de Vida Lifespan y Outbox Worker ---


async def _outbox_worker_loop() -> None:
    """Loop asíncrono de fondo para procesar reintentos en lead_notifications_outbox."""
    from src.infrastructure.fastapi.dependencies import get_outbox_processor

    logger.info("[OutboxWorker] Tarea de fondo iniciada (intervalo: %ds)", config.OUTBOX_WORKER_INTERVAL_S)
    while True:
        try:
            await asyncio.sleep(config.OUTBOX_WORKER_INTERVAL_S)
            processor = get_outbox_processor()
            result = await processor.process_pending(limit=10, max_attempts=5, min_age_s=MARGEN_ENVIO_EN_CURSO_S)
            if result.get("processed", 0) > 0:
                logger.info("[OutboxWorker] Reintentos procesados: %s", result)
        except asyncio.CancelledError:
            logger.info("[OutboxWorker] Tarea de fondo cancelada gracefully")
            break
        except Exception as exc:  # noqa: BLE001
            logger.exception("[OutboxWorker] Excepción en ciclo de reintentos: %s", type(exc).__name__)


async def _purge_loop_claves_envio() -> None:
    """Retención: borra las claves de envío más antiguas que SUBMISSION_KEY_RETENTION_DAYS (30 por defecto)."""
    from src.infrastructure.fastapi.dependencies import get_lead_repository

    logger.info(
        "[SubmissionPurge] Retención de claves de envío: %sd, cada %ss",
        config.SUBMISSION_KEY_RETENTION_DAYS,
        config.SUBMISSION_PURGE_INTERVAL_S,
    )
    while True:
        try:
            await asyncio.sleep(config.SUBMISSION_PURGE_INTERVAL_S)
            corte = datetime.utcnow() - timedelta(days=config.SUBMISSION_KEY_RETENTION_DAYS)
            borradas = await get_lead_repository().purge_submission_keys(corte)
            if borradas:
                logger.info("[SubmissionPurge] Claves de envío purgadas: %s", borradas)
        except asyncio.CancelledError:
            logger.info("[SubmissionPurge] Tarea de purga cancelada gracefully")
            break
        except Exception as exc:  # noqa: BLE001
            logger.exception("[SubmissionPurge] Excepción en purga de claves: %s", type(exc).__name__)


@contextlib.asynccontextmanager
async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
    """Gestiona el inicio y parada ordenada de tareas en segundo plano."""
    worker_task: asyncio.Task[None] | None = None
    if config.OUTBOX_WORKER_ENABLED:
        worker_task = asyncio.create_task(_outbox_worker_loop(), name="outbox_worker_loop")
    purge_task = asyncio.create_task(_purge_loop_claves_envio(), name="submission_purge_loop")
    try:
        yield
    finally:
        for tarea in (worker_task, purge_task):
            if tarea and not tarea.done():
                tarea.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await tarea


# --- Inicialización de FastAPI ---

# Falla al arrancar si falta DATABASE_URL: sin base no hay leads que guardar.
config.require_database_url()
app = FastAPI(title=config.APP_TITLE, lifespan=lifespan)
app.state.config = config
app.middleware("http")(request_id_middleware)
app.middleware("http")(rate_limit_middleware)
app.middleware("http")(canonical_redirect_middleware)
app.middleware("http")(security_headers_middleware)
app.middleware("http")(noindex_middleware)
app.middleware("http")(cache_control_middleware)
app.middleware("http")(metrics_middleware)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.mount("/static", CachedStaticFiles(directory=config.STATIC_DIR), name="static")

# --- Manejadores de error ---


def _render_404_response(request: Request, status_code: int = 404) -> Any:
    """Renderiza la respuesta 404 (o redirección 301 si existe en redirects).

    Con status 410 (contenido retirado a propósito) no busca redirecciones.
    """
    path = request.url.path
    if status_code == 404 and not path.startswith("/api"):
        redirects = data_service.get_redirects()
        target = redirects.get(path) if path.startswith("/static") else destino_redireccion(path, redirects)
        if target:
            return RedirectResponse(url=target, status_code=301)

    contenido: ContenidoModel = get_contenido()
    seo: dict[str, Any] = {
        "title": f"Página no encontrada | {contenido.brand.brandName}",
        "description": "La página solicitada no existe.",
        "canonical_url": canonical_url(request.url),
        "site_name": contenido.brand.brandName,
        "og_image": contenido.seo.og_image,
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    context: dict[str, Any] = {
        "request": request,
        "brand": contenido.brand.model_dump(),
        "content": contenido.content.model_dump(),
        "seo": seo,
        "footer": contenido.footer.model_dump() if contenido.footer else None,
        "page_robots": "noindex,follow",
    }
    return templates.TemplateResponse(request=request, name="404.html", context=context, status_code=status_code)


def _render_500_response(request: Request, status_code: int) -> Any:
    """Renderiza la página amigable de error 500 para usuarios web."""
    contenido = get_contenido()
    seo_500: dict[str, Any] = {
        "title": f"Inconveniente en el Servidor | {contenido.brand.brandName}",
        "description": "Estamos trabajando para resolver un inconveniente técnico. Podés contactarnos directamente por WhatsApp.",
        "canonical_url": canonical_url(request.url),
        "site_name": contenido.brand.brandName,
        "og_image": contenido.seo.og_image,
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    context_500: dict[str, Any] = {
        "request": request,
        "brand": contenido.brand.model_dump(),
        "content": contenido.content.model_dump(),
        "seo": seo_500,
        "footer": contenido.footer.model_dump() if contenido.footer else None,
        "page_robots": "noindex,nofollow",
    }
    return templates.TemplateResponse(request=request, name="500.html", context=context_500, status_code=status_code)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> Any:
    if exc.status_code in (404, 410):
        return _render_404_response(request, exc.status_code)

    if exc.status_code >= 500:
        return _render_500_response(request, exc.status_code)

    if request.url.path.startswith("/api/"):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    response = HTMLResponse(
        content=f"<h1>Error {exc.status_code}</h1><p>Error interno del servidor</p>", status_code=exc.status_code
    )
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


# --- Registro de Routers ---
from src.infrastructure.fastapi.routers.caso_routes import router as caso_router
from src.infrastructure.fastapi.routers.chatwoot_routes import router as chatwoot_router
from src.infrastructure.fastapi.routers.contact_routes import router as contact_router
from src.infrastructure.fastapi.routers.course_routes import router as course_router
from src.infrastructure.fastapi.routers.guia_routes import router as guia_router
from src.infrastructure.fastapi.routers.indexnow_routes import router as indexnow_router
from src.infrastructure.fastapi.routers.industry_routes import router as industry_router
from src.infrastructure.fastapi.routers.landing_routes import router as landing_router
from src.infrastructure.fastapi.routers.main_routes import router as main_router
from src.infrastructure.fastapi.routers.rastreo_routes import router as rastreo_router
from src.infrastructure.fastapi.routers.salud_routes import router as salud_router
from src.infrastructure.fastapi.routers.seo_routes import router as seo_router

# Eliminamos el prefijo para respetar la estructura de URLs solicitada
app.include_router(salud_router)
app.include_router(main_router)
app.include_router(rastreo_router)
app.include_router(chatwoot_router)
app.include_router(indexnow_router)  # Después de main_router: sus .txt fijos tienen prioridad.
app.include_router(industry_router)
app.include_router(contact_router)
app.include_router(landing_router)
app.include_router(course_router)
app.include_router(caso_router)
app.include_router(guia_router)
app.include_router(seo_router)  # Debe ir último: sus rutas /{provincia} y /{provincia}/{municipio} son catch-all
