"""tests/e2e/test_footer_e_iconos.py — Footer visible en escritorio e íconos SVG sin fuente de íconos (#262)."""

import re
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RUTAS = (
    "/",
    "/contact",
    "/guias/guia-calculo-potencia-contratada-t2-t3",
    "/industria/papelera",
    "/industria/grafica",
    "/landing/electronica-industrial-grafica-papelera",
)


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("ruta", RUTAS)
async def test_pagina_sin_iconos_vacios_y_con_footer_abierto(ruta: str) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get(ruta)

    assert response.status_code == 200
    assert '<i class="bi ' not in response.text
    grupos = re.findall(r"<details[^>]*c-home-footer__nav-group[^>]*>", response.text)
    assert all(grupo.startswith("<details open ") for grupo in grupos)
    for svg in re.findall(r'<svg[^>]*class="bi [^>]*>\s*</svg>', response.text):
        raise AssertionError(f"Ícono sin trazado: {svg}")


def test_todo_icono_referenciado_tiene_trazado() -> None:
    icon = (REPO_ROOT / "templates/sitio/partials/components/icon.html").read_text(encoding="utf-8")
    definidos = set(re.findall(r"^\s*'([a-z0-9-]+)':", icon, re.M))
    usados: set[str] = set()
    for plantilla in (REPO_ROOT / "templates/sitio").rglob("*.html"):
        usados.update(re.findall(r"bootstrap_icon\('([a-z0-9-]+)'", plantilla.read_text(encoding="utf-8")))
    for datos in (REPO_ROOT / "data").rglob("*.yaml"):
        usados.update(re.findall(r'icon:\s*"?bi-([a-z0-9-]+)', datos.read_text(encoding="utf-8")))

    assert usados - definidos == set()
    for plantilla in (REPO_ROOT / "templates/sitio").rglob("*.html"):
        assert '<i class="bi ' not in plantilla.read_text(encoding="utf-8"), plantilla
