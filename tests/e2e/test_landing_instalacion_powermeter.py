"""tests/e2e/test_landing_instalacion_powermeter.py — Landing de instalación de Powermeter y qué mide cada equipo."""

import re
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.domain.chat.entities import LINEAS
from src.infrastructure.fastapi.app import app

BASE = "https://datamaq.com.ar"
RUTA = "/landing/instalacion-powermeter"
CONTENIDO = [Path("data/content"), Path("data/seo"), Path("data/core/guias"), Path("templates/sitio/landings")]


async def _html(ruta: str) -> str:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as client:
        respuesta = await client.get(ruta)
    assert respuesta.status_code == 200
    return respuesta.text


@pytest.mark.asyncio
async def test_landing_con_equipos_pasos_y_formulario() -> None:
    html = await _html(RUTA)
    for texto in ("SmartPlus", "Smart Pro", "Gateway", "Automate", "Cómo es la instalación"):
        assert texto in html, texto
    assert "form_instalacion_powermeter" in html
    assert 'data-localidad="Zona Norte del GBA y alrededores"' in html
    titulo = re.search(r"<title>([^<]*)</title>", html)
    assert titulo is not None
    assert len(titulo.group(1)) <= 60


@pytest.mark.asyncio
async def test_bloque_para_consultores_solo_en_esta_landing() -> None:
    html = await _html(RUTA)
    assert "¿Sos consultor o vendés equipos?" in html
    assert "no les ofrecemos servicios por nuestra cuenta" in html
    assert 'data-cta="aliados"' not in await _html("/landing/factor-potencia")


@pytest.mark.asyncio
async def test_no_se_presenta_como_instalador_oficial() -> None:
    assert "oficial" not in (await _html(RUTA)).lower()


@pytest.mark.asyncio
async def test_sitemap_incluye_la_landing() -> None:
    assert f"<loc>{BASE}{RUTA}</loc>" in await _html("/sitemap.xml")


def test_el_chat_ofrece_la_instalacion() -> None:
    assert "instalacion_powermeter" in {linea.valor for linea in LINEAS}


def test_no_se_prometen_mediciones_sin_respaldo() -> None:
    """DataMaq no tiene instrumental clase A y la ficha de Smart Pro no menciona transitorios."""
    prohibido = re.compile(r"instrumental de clase A|transitorios|armónico 31", re.IGNORECASE)
    archivos = [p for base in CONTENIDO for p in base.rglob("*") if p.suffix in {".yaml", ".html"}]
    assert archivos
    con_promesa = [str(p) for p in archivos if prohibido.search(p.read_text(encoding="utf-8"))]
    assert con_promesa == []
