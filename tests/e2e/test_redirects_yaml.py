"""tests/e2e/test_redirects_yaml.py

Cada entrada de data/config/redirects.yaml responde 301 en un solo salto hacia una
URL vigente (200), así ni Google ni Bing encuentran 404 ni cadenas de redirección.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.adapters.lms.presenters.presentador import present_course
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app

REDIRECTS = crear_data_service().get_redirects()

# 404 que recibían bots verificados según la auditoría de logs de Nginx (2026-11).
BOTS_404 = {
    "/landing/calidad-de-energia": "/landing/calidad-energia",
    "/contacto": "/contact",
    "/course": "/cursos",
    "/curos": "/cursos",
    "/corse": "/cursos",
    "/product/relevamiento-tecnico-y-visita-a-planta": "/landing/eficiencia-energetica",
    "/product/solucion-de-automatizacion-a-medida": "/landing/telemetria-industrial",
    "/shop": "/",
}


async def _get(ruta: str) -> tuple[int, str]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        r = await ac.get(ruta, follow_redirects=False)
    return int(r.status_code), str(r.headers.get("location", ""))


def test_mapa_incluye_los_404_de_bots() -> None:
    for origen, destino in BOTS_404.items():
        assert REDIRECTS.get(origen) == destino


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize(("origen", "destino"), sorted(REDIRECTS.items()))
async def test_redireccion_301_de_un_salto_a_url_vigente(origen: str, destino: str) -> None:
    status, location = await _get(origen)
    assert status == 301, f"{origen} respondió {status}"
    assert location.endswith(destino)
    status_destino, _ = await _get(destino)
    assert status_destino == 200, f"{origen} → {destino} termina en {status_destino}, no en 200"


def test_ningun_origen_es_destino_de_otra_redireccion() -> None:
    """Evita cadenas: si A→B y B→C, A tiene que apuntar directo a C."""
    assert not set(REDIRECTS) & set(REDIRECTS.values())


def test_redirect_og_lenguajes_electronicos_basico_webp() -> None:
    """El activo legacy /static/media/cursos/og-lenguajes-electronicos-basico.webp responde 301 a una OG vigente 200."""
    origen = "/static/media/cursos/og-lenguajes-electronicos-basico.webp"
    with TestClient(app, base_url="https://datamaq.com.ar") as client:
        resp = client.get(origen, follow_redirects=False)
        assert resp.status_code == 301
        location = resp.headers["location"]
        assert location.endswith("/static/og/og-default.jpg")

        resp_destino = client.get(location, follow_redirects=False)
        assert resp_destino.status_code == 200
        content_type = resp_destino.headers["content-type"].split(";")[0].strip()
        assert content_type in {"image/png", "image/jpeg"}


@pytest.mark.parametrize(
    "origen",
    [
        "/static/media/cursos/og-fastapi-avanzado.webp",
        "/static/og/og-fastapi-avanzado.jpg",
        "/static/media/powermeter.svg",
        "/static/og/powermeter.png",
    ],
)
def test_redirect_de_imagenes_retiradas_o_renombradas(origen: str) -> None:
    with TestClient(app, base_url="https://datamaq.com.ar") as client:
        resp = client.get(origen, follow_redirects=False)
        assert resp.status_code == 301
        assert client.get(resp.headers["location"], follow_redirects=False).status_code == 200


def test_cursos_presentados_apuntan_a_og_image_existente() -> None:
    """Ningún curso presentado por present_course debe fabricar una ruta og_image inexistente en static/."""
    for curso in crear_data_service().get_cursos():
        presented = present_course(curso)
        og_image = str(presented.get("og_image") or "")
        assert og_image.startswith("/static/"), f"{curso.slug}: og_image inesperada {og_image}"
        assert Path(og_image.lstrip("/")).is_file(), f"{curso.slug}: og_image inexistente {og_image}"
