"""src/infrastructure/fastapi/routers/salud_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import secrets
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from src.infrastructure.fastapi.metrics import registry
from src.infrastructure.settings.config import config

router = APIRouter()

# --- Health Endpoints ---


@router.api_route("/healthz", methods=["GET", "HEAD"])
async def healthz():
    """Liveness probe: la app responde."""
    return {"status": "ok"}


_HEADERS_DE_PROXY = ("x-forwarded-for", "x-real-ip", "cf-connecting-ip", "forwarded")


def _metrics_autorizado(request: Request) -> bool:
    token = config.METRICS_TOKEN
    if token and secrets.compare_digest(request.headers.get("authorization", ""), f"Bearer {token}"):
        return True
    peer = request.client.host if request.client else ""
    return peer in ("127.0.0.1", "::1") and not any(h in request.headers for h in _HEADERS_DE_PROXY)


@router.api_route("/metrics", methods=["GET", "HEAD"])
async def metrics(request: Request) -> Response:
    """Métricas operativas en formato Prometheus text exposition (protegidas, #228).

    Se sirven con `Authorization: Bearer <METRICS_TOKEN>` o a un scraper local
    (peer loopback y sin headers de proxy: no viene de Internet a través de Nginx).
    Cualquier otro pedido recibe 404, para no revelar que el endpoint existe.
    """
    if not _metrics_autorizado(request):
        raise HTTPException(status_code=404)
    return Response(content=registry.render(), media_type="text/plain; version=0.0.4; charset=utf-8")


@router.api_route("/ready", methods=["GET", "HEAD"])
async def ready() -> JSONResponse:
    """Readiness probe: verifica que la DB de leads sea accesible y public/ esté generado."""
    from src.infrastructure.fastapi.dependencies import get_lead_repository

    public_ready = (Path(config.PUBLIC_DIR) / "index.html").is_file()
    try:
        repo = get_lead_repository()
        db_healthy = await repo.is_healthy()
        checks: dict[str, bool] = {"db_accessible": db_healthy, "public_ready": public_ready}
        if db_healthy and public_ready:
            return JSONResponse(status_code=200, content={"status": "ok", "checks": checks})
        return JSONResponse(status_code=503, content={"status": "not_ready", "checks": checks})
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "checks": {"db_accessible": False, "public_ready": public_ready, "error": str(e)},
            },
        )
