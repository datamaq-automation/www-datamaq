"""src/infrastructure/fastapi/routers/industry_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from src.application.content.dtos.content_dto import IndustriaModel
from src.infrastructure.fastapi.dependencies import get_industrias, respuesta_publica

router = APIRouter()


@router.api_route("/industria/{industria}", methods=["GET", "HEAD"])
async def pagina_industria(
    industria: str,
    industrias_data: IndustriaModel = Depends(get_industrias),
) -> Response:
    if not industrias_data.industrias.get(industria):
        raise HTTPException(status_code=404, detail="Industria no encontrada")
    return respuesta_publica(f"/industria/{industria}")
