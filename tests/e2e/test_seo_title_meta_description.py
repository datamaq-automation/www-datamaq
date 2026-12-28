"""tests/e2e/test_seo_title_meta_description.py

Campos opcionales `seo_title` y `meta_description` en guías, casos y landings (Issue #82):
si están en data/ reemplazan al title y a la meta description; si faltan, el snippet
no cambia (título + marca y resumen o subtítulo visible).
"""

import re
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.adapters.seo.presenters.presentador import resolver_titulo_y_descripcion
from src.application.content.dtos.content_dto import CasoModel, GuiaModel, LandingCampaignModel
from src.application.content.use_cases.data_service import DataService
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.ctx_editorial import (
    contexto_detalle_caso,
    contexto_detalle_guia,
    contexto_landing,
)
from src.infrastructure.plantillas.generador import LANDINGS_PLANTILLAS
from src.infrastructure.plantillas.motor import renderizar, ruta_archivo_publico
from src.infrastructure.settings.config import config

TITLE_CORTO = "Title corto de prueba | DataMaq"
DESCRIPCION_CORTA = "Descripción corta de prueba para el snippet de búsqueda."


def _title(html: str) -> str:
    m = re.search(r"<title>(.*?)</title>", html, re.S)
    assert m is not None
    return m.group(1).strip()


async def _get(ruta: str) -> tuple[int, str]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get(ruta)
    return int(r.status_code), str(r.text)


def _meta(html: str, atributo: str, nombre: str) -> str:
    m = re.search(rf"<meta {atributo}=['\"]{re.escape(nombre)}['\"] content=['\"](.*?)['\"]>", html, re.S)
    assert m is not None, f"falta meta {nombre}"
    return m.group(1)


# --- helper puro -------------------------------------------------------------


def test_helper_sin_campos_usa_titulo_mas_marca_y_descripcion_visible() -> None:
    assert resolver_titulo_y_descripcion(titulo="Guía larga", descripcion="Resumen", marca="DataMaq") == (
        "Guía larga | DataMaq",
        "Resumen",
    )


def test_helper_con_campos_los_usa_tal_cual() -> None:
    assert resolver_titulo_y_descripcion(
        titulo="Guía larga",
        descripcion="Resumen",
        marca="DataMaq",
        seo_title=" Corto | DataMaq ",
        meta_description=" Desc corta ",
    ) == ("Corto | DataMaq", "Desc corta")


@pytest.mark.parametrize("vacio", ["", "   "])
def test_helper_campos_vacios_caen_al_fallback(vacio: str) -> None:
    assert resolver_titulo_y_descripcion(
        titulo="T", descripcion="D", marca="M", seo_title=vacio, meta_description=vacio
    ) == ("T | M", "D")


def test_modelos_aceptan_campos_opcionales() -> None:
    for modelo in (GuiaModel, CasoModel, LandingCampaignModel):
        assert modelo.model_fields["seo_title"].default is None
        assert modelo.model_fields["meta_description"].default is None


# --- rutas -------------------------------------------------------------------


def _primera_guia() -> GuiaModel:
    return crear_data_service().get_guias()[0]


def _primer_caso() -> CasoModel:
    return crear_data_service().get_casos()[0]


@pytest.mark.asyncio  # type: ignore
async def test_guia_sin_campos_mantiene_snippet_actual() -> None:
    guia = _primera_guia()
    _, html = await _get(f"/guias/{guia.slug}")
    assert _title(html).startswith(guia.title.split("&")[0][:20])
    assert _title(html).endswith("| DataMaq")


@pytest.mark.asyncio  # type: ignore
async def test_guia_con_campos_usa_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    guia = _primera_guia().model_copy(update={"seo_title": TITLE_CORTO, "meta_description": DESCRIPCION_CORTA})
    monkeypatch.setattr(DataService, "get_guia_por_slug", lambda _self, _slug: guia)  # type: ignore
    service = crear_data_service(data_dir=config.DATA_DIR)
    plantilla, ctx = contexto_detalle_guia(service.get_contenido(), service, guia.slug)
    destino = ruta_archivo_publico(f"/guias/{guia.slug}", public_dir=tmp_path)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(renderizar(plantilla, ctx), encoding="utf-8")
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    _, html = await _get(f"/guias/{guia.slug}")
    assert _title(html) == TITLE_CORTO
    assert _meta(html, "name", "description") == DESCRIPCION_CORTA
    assert _meta(html, "property", "og:title") == TITLE_CORTO
    assert _meta(html, "property", "og:description") == DESCRIPCION_CORTA


@pytest.mark.asyncio  # type: ignore
async def test_caso_con_campos_usa_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    caso = _primer_caso().model_copy(update={"seo_title": TITLE_CORTO, "meta_description": DESCRIPCION_CORTA})
    monkeypatch.setattr(DataService, "get_caso_por_slug", lambda _self, _slug: caso)  # type: ignore
    service = crear_data_service(data_dir=config.DATA_DIR)
    plantilla, ctx = contexto_detalle_caso(service.get_contenido(), service, caso.slug)
    destino = ruta_archivo_publico(f"/casos/{caso.slug}", public_dir=tmp_path)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(renderizar(plantilla, ctx), encoding="utf-8")
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    _, html = await _get(f"/casos/{caso.slug}")
    assert _title(html) == TITLE_CORTO
    assert _meta(html, "name", "description") == DESCRIPCION_CORTA


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize(
    "slug",
    [
        "calidad-energia",
        "telemetria-industrial",
        "planos-electricos",
        "montaje-electromecanico-bt",
        "eficiencia-energetica",
    ],
)
async def test_landings_con_campos_usan_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, slug: str) -> None:
    original = DataService.get_landing_campaign

    def fake(self: DataService, s: str) -> Any:
        campaign = original(self, s)
        assert campaign is not None
        return campaign.model_copy(update={"seo_title": TITLE_CORTO, "meta_description": DESCRIPCION_CORTA})

    monkeypatch.setattr(DataService, "get_landing_campaign", fake)
    service = crear_data_service(data_dir=config.DATA_DIR)
    plantilla_landing = dict(LANDINGS_PLANTILLAS)[slug]
    plantilla, ctx = contexto_landing(service.get_contenido(), service, slug, plantilla_landing)
    destino = ruta_archivo_publico(f"/landing/{slug}", public_dir=tmp_path)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(renderizar(plantilla, ctx), encoding="utf-8")
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    status, html = await _get(f"/landing/{slug}")
    assert status == 200
    assert _title(html) == TITLE_CORTO
    assert _meta(html, "name", "description") == DESCRIPCION_CORTA


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("slug", ["calidad-energia", "eficiencia-energetica"])
async def test_landings_sin_campos_mantienen_hero(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, slug: str) -> None:
    original = DataService.get_landing_campaign

    def sin_campos(self: DataService, s: str) -> Any:
        campaign = original(self, s)
        assert campaign is not None
        return campaign.model_copy(update={"seo_title": None, "meta_description": None})

    monkeypatch.setattr(DataService, "get_landing_campaign", sin_campos)
    service = crear_data_service(data_dir=config.DATA_DIR)
    campaign = service.get_landing_campaign(slug)
    assert campaign is not None
    plantilla_landing = dict(LANDINGS_PLANTILLAS)[slug]
    plantilla, ctx = contexto_landing(service.get_contenido(), service, slug, plantilla_landing)
    destino = ruta_archivo_publico(f"/landing/{slug}", public_dir=tmp_path)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(renderizar(plantilla, ctx), encoding="utf-8")
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    _, html = await _get(f"/landing/{slug}")
    assert _title(html) == f"{campaign.hero_title} | DataMaq"
