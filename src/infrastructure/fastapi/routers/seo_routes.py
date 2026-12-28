"""src/infrastructure/fastapi/routers/seo_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from src.application.content.dtos.datos_dto import Geografia
from src.infrastructure.fastapi.dependencies import get_geografia, respuesta_publica

router = APIRouter()


@router.api_route("/{provincia}", methods=["GET", "HEAD"])
async def pagina_provincia(
    provincia: str,
    geografia: Geografia = Depends(get_geografia),
) -> Response:
    """Página hub de provincia: lista los municipios y sus localidades."""
    if not geografia.get("localidades", {}).get(provincia):
        raise HTTPException(status_code=404, detail="Provincia no encontrada")
    return respuesta_publica(f"/{provincia}")


@router.api_route("/{provincia}/{municipio}", methods=["GET", "HEAD"])
async def pagina_municipio(
    provincia: str,
    municipio: str,
    geografia: Geografia = Depends(get_geografia),
) -> Response:
    """Página hub de municipio: lista las localidades."""
    if not geografia.get("localidades", {}).get(provincia, {}).get(municipio):
        raise HTTPException(status_code=404, detail="Municipio no encontrado")
    return respuesta_publica(f"/{provincia}/{municipio}")


@router.api_route("/{provincia}/{municipio}/{localidad}", methods=["GET", "HEAD"])
async def pagina_localidad(
    provincia: str,
    municipio: str,
    localidad: str,
    geografia: Geografia = Depends(get_geografia),
) -> Response:
    """Página de localidad específica."""
    if not geografia.get("localidades", {}).get(provincia, {}).get(municipio, {}).get(localidad):
        raise HTTPException(status_code=404, detail="Localidad no encontrada")
    return respuesta_publica(f"/{provincia}/{municipio}/{localidad}")
