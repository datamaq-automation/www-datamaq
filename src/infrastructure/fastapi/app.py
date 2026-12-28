"""src/infrastructure/fastapi/app.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import contextlib
from collections.abc import AsyncIterator, Awaitable
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.exceptions import HTTPException

from src.application.leads.use_cases.outbox_processor import MARGEN_ENVIO_EN_CURSO_S
from src.domain.leads.services.avisos import MAX_INTENTOS
from src.infrastructure.composicion.chat import comprobar_chat, crear_pase_por_inactividad
from src.infrastructure.composicion.leads import crear_abrir_conversaciones
from src.infrastructure.composicion.segundo_plano import segundo_plano
from src.infrastructure.fastapi.dependencies import CachedStaticFiles, data_service
from src.infrastructure.fastapi.memoria_arranque import apartar_lo_cargado
from src.infrastructure.fastapi.metrics import metrics_middleware
from src.infrastructure.fastapi.middleware import (
    cache_control_middleware,
    canonical_redirect_middleware,
    noindex_middleware,
    rate_limit_middleware,
    request_id_middleware,
    security_headers_middleware,
)
from src.infrastructure.plantillas.motor import leer_pagina_publica
from src.infrastructure.plantillas.urls_seo import destino_redireccion
from src.infrastructure.settings.config import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)
# Los casos de uso registran con el nombre de su módulo (`src.…`): sin esto, sus líneas INFO no salen.
setup_logger("src", debug=config.DEBUG)

# --- Ciclo de Vida Lifespan y Outbox Worker ---


async def _outbox_worker_loop() -> None:
    """Loop asíncrono de fondo para procesar reintentos en lead_notifications_outbox."""
    from src.infrastructure.fastapi.dependencies import get_outbox_processor

    logger.info("[OutboxWorker] Tarea de fondo iniciada (intervalo: %ds)", config.OUTBOX_WORKER_INTERVAL_S)
    while True:
        try:
            await asyncio.sleep(config.OUTBOX_WORKER_INTERVAL_S)
            processor = get_outbox_processor()
            result = await processor.process_pending(
                limit=10, max_attempts=MAX_INTENTOS, min_age_s=MARGEN_ENVIO_EN_CURSO_S
            )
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
            corte = datetime.now(UTC) - timedelta(days=config.SUBMISSION_KEY_RETENTION_DAYS)
            borradas = await get_lead_repository().purge_submission_keys(corte)
            if borradas:
                logger.info("[SubmissionPurge] Claves de envío purgadas: %s", borradas)
        except asyncio.CancelledError:
            logger.info("[SubmissionPurge] Tarea de purga cancelada gracefully")
            break
        except Exception as exc:  # noqa: BLE001
            logger.exception("[SubmissionPurge] Excepción en purga de claves: %s", type(exc).__name__)


PASE_CADA_S = 30
CRM_CADA_S = 60
PASE_AL_APAGAR_S = 30
"""Sumado a lo que esperan los avisos, menos que los 90 s que da systemd."""


async def _terminar_antes_de_apagar[T](trabajo: Awaitable[T]) -> T:
    """Cortar un pase entre el correo y el borrado de la espera repetiría el correo al volver."""
    tarea = asyncio.ensure_future(trabajo)
    try:
        return await asyncio.shield(tarea)
    except asyncio.CancelledError:
        await asyncio.wait({tarea}, timeout=PASE_AL_APAGAR_S)
        raise


async def _pase_loop_chat() -> None:
    """Pasa a una persona las conversaciones del chat en las que el visitante dejó de contestar (#353)."""
    pasar = crear_pase_por_inactividad()
    if pasar is None:
        return
    logger.info("[Chat] Pase por inactividad a los %s minutos", config.CHAT_PASE_INACTIVIDAD_MIN)
    while True:
        await asyncio.sleep(PASE_CADA_S)
        try:
            await _terminar_antes_de_apagar(pasar())
        except Exception as exc:  # noqa: BLE001
            # Sin la traza: la consulta a la base lleva el número de conversación.
            logger.error("[Chat] Falló una pasada del pase por inactividad: %s", type(exc).__name__)  # noqa: TRY400


async def _crm_loop_formulario() -> None:
    """Abre en Chatwoot la conversación de cada consulta del formulario. Apagado, no hace nada."""
    abrir = crear_abrir_conversaciones()
    if abrir is None:
        return
    logger.info("[CRM] El formulario abre conversaciones en la bandeja %s", config.CHATWOOT_FORMULARIO_INBOX_ID)
    while True:
        await asyncio.sleep(CRM_CADA_S)
        try:
            await abrir.ejecutar(_terminar_antes_de_apagar)
        except Exception as exc:  # noqa: BLE001
            # Sin la traza: puede llevar datos de la persona.
            logger.error("[CRM] Falló una pasada: %s", type(exc).__name__)  # noqa: TRY400


@contextlib.asynccontextmanager
async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
    """Gestiona el inicio y parada ordenada de tareas en segundo plano."""
    logger.info("[Config] Entorno: %s", config.describir_entorno())
    config.require_public_dir()
    worker_task: asyncio.Task[None] | None = None
    if config.OUTBOX_WORKER_ENABLED:
        worker_task = asyncio.create_task(_outbox_worker_loop(), name="outbox_worker_loop")
    purge_task = asyncio.create_task(_purge_loop_claves_envio(), name="submission_purge_loop")
    chat_task = asyncio.create_task(comprobar_chat(), name="comprobar_chat")
    pase_task = asyncio.create_task(_pase_loop_chat(), name="chat_pase_loop")
    crm_task = asyncio.create_task(_crm_loop_formulario(), name="crm_formulario_loop")
    apartar_lo_cargado(logger)
    try:
        yield
    finally:
        await segundo_plano.esperar()
        # Todas a la vez: cada una puede demorar hasta PASE_AL_APAGAR_S, y de a una se pasarían del límite de systemd.
        tareas = [t for t in (worker_task, purge_task, chat_task, pase_task, crm_task) if t and not t.done()]
        for tarea in tareas:
            tarea.cancel()
        await asyncio.gather(*tareas, return_exceptions=True)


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
    """Sirve la página estática 404 (o redirección 301 si existe en redirects).

    Con status 410 (contenido retirado a propósito) no busca redirecciones.
    """
    path = request.url.path
    if status_code == 404 and not path.startswith("/api"):
        redirects = data_service.get_redirects()
        target = redirects.get(path) if path.startswith("/static") else destino_redireccion(path, redirects)
        if target:
            return RedirectResponse(url=target, status_code=301)

    html = leer_pagina_publica("/404.html")
    if html is not None:
        return HTMLResponse(content=html, status_code=status_code)
    return JSONResponse(status_code=status_code, content={"detail": "Página no encontrada"})


def _render_500_response(request: Request, status_code: int) -> Any:
    """Sirve la página estática de error 500 para usuarios web."""
    html = leer_pagina_publica("/500.html")
    if html is not None:
        return HTMLResponse(content=html, status_code=status_code)
    return JSONResponse(status_code=status_code, content={"detail": "Error interno del servidor"})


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
from src.infrastructure.fastapi.routers.chat_routes import router as chat_router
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


def registrar_asistente(aplicacion: FastAPI) -> None:
    """API del asistente según ASISTENTE_HABILITADO. Apagado, 404 explícito: si no, el catch-all de SEO daría 405."""
    if config.ASISTENTE_HABILITADO:
        # Import diferido: construir el router crea data/asistente.db.
        from src.infrastructure.composicion.asistente import obtener_router_asistente

        aplicacion.include_router(obtener_router_asistente())
        return

    @aplicacion.api_route("/api/asistente/{_resto:path}", methods=["GET", "POST"], include_in_schema=False)
    async def asistente_apagado(_resto: str) -> None:
        raise HTTPException(status_code=404)


# Eliminamos el prefijo para respetar la estructura de URLs solicitada
app.include_router(salud_router)
app.include_router(main_router)
app.include_router(rastreo_router)
app.include_router(chatwoot_router)
app.include_router(chat_router)
registrar_asistente(app)
app.include_router(indexnow_router)  # Después de main_router: sus .txt fijos tienen prioridad.
app.include_router(industry_router)
app.include_router(contact_router)
app.include_router(landing_router)
app.include_router(course_router)
app.include_router(caso_router)
app.include_router(guia_router)
app.include_router(seo_router)  # Debe ir último: sus rutas /{provincia} y /{provincia}/{municipio} son catch-all
