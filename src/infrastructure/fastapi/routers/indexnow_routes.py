"""src/infrastructure/fastapi/routers/indexnow_routes.py — Archivo de clave de IndexNow (issue #261)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse

from src.application.content.use_cases.data_service import DataService
from src.infrastructure.fastapi.dependencies import get_cursos_service

router = APIRouter()


@router.api_route("/{clave}.txt", methods=["GET", "HEAD"])
async def indexnow_key(clave: str, cursos_service: DataService = Depends(get_cursos_service)) -> PlainTextResponse:
    """Responde con la clave de IndexNow solo si coincide con data/config/indexnow.yaml.

    Va después de main_router en app.py: los .txt fijos (robots, humans, llms) tienen prioridad.
    Cualquier otro .txt que no sea la clave responde 404.
    """
    if clave != cursos_service.get_indexnow().key:
        raise HTTPException(status_code=404, detail="No encontrado")
    return PlainTextResponse(clave, media_type="text/plain; charset=utf-8")
