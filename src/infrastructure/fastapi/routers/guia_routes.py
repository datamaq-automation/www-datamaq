"""src/infrastructure/fastapi/routers/guia_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from src.application.content.use_cases.data_service import DataService
from src.infrastructure.fastapi.dependencies import get_cursos_service, respuesta_publica

router = APIRouter(prefix="/guias", tags=["guias"])


@router.api_route("", methods=["GET", "HEAD"])
async def listado_guias() -> Response:
    return respuesta_publica("/guias")


@router.api_route("/{guia_slug}", methods=["GET", "HEAD"])
async def detalle_guia(
    guia_slug: str,
    guias_service: DataService = Depends(get_cursos_service),
) -> Response:
    if not guias_service.get_guia_por_slug(guia_slug):
        raise HTTPException(status_code=404, detail="Guía no encontrada")
    return respuesta_publica(f"/guias/{guia_slug}")
