"""src/infrastructure/fastapi/routers/caso_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from src.application.content.use_cases.data_service import DataService
from src.infrastructure.fastapi.dependencies import get_cursos_service, respuesta_publica

router = APIRouter(prefix="/casos", tags=["casos"])


@router.api_route("", methods=["GET", "HEAD"])
async def listado_casos() -> Response:
    return respuesta_publica("/casos")


@router.api_route("/{caso_slug}", methods=["GET", "HEAD"])
async def detalle_caso(
    caso_slug: str,
    casos_service: DataService = Depends(get_cursos_service),
) -> Response:
    if not casos_service.get_caso_por_slug(caso_slug):
        raise HTTPException(status_code=404, detail="Caso no encontrado")
    return respuesta_publica(f"/casos/{caso_slug}")
