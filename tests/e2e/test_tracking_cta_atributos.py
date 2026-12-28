"""tests/e2e/test_tracking_cta_atributos.py — Atribución de clics de WhatsApp (data-cta).

El listener de static/js/app.js registra TODO enlace a wa.me y el FAB, con o sin data-cta.
data-cta/data-landing solo refinan la etiqueta que llega a la alerta de Telegram. Estas pruebas
fijan que cada enlace de WhatsApp de las páginas de tráfico principal tenga una etiqueta, para
que la alerta diga qué botón se tocó.
"""

from html.parser import HTMLParser
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.motor import obtener_entorno

PAGINAS_CON_WHATSAPP = [
    "/",
    "/contact",
    "/calidad-energia",
    "/telemetria-industrial",
    "/planos-electricos",
    "/landing/bancos-capacitores",
    "/landing/montaje-electromecanico-bt",
    "/landing/eficiencia-energetica",
    "/buenos-aires/escobar/garin",
    "/guias/detectar-potencia-contratada-de-mas",
    "/cursos/electronica-industrial-inicial",
    "/cursos/electronica-industrial-inicial/que-es-automatizacion-industrial",
    "/ruta-que-no-existe-para-404",
]


class _AnclasWhatsApp(HTMLParser):
    """Recolecta los atributos de cada <a> cuyo href apunta a wa.me."""

    def __init__(self) -> None:
        super().__init__()
        self.anclas: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        atributos = dict(attrs)
        href = atributos.get("href") or ""
        if "wa.me" in href:
            self.anclas.append(atributos)


def _anclas_whatsapp(html: str) -> list[dict[str, str | None]]:
    parser = _AnclasWhatsApp()
    parser.feed(html)
    return parser.anclas


async def _get(path: str) -> str:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get(path)
    return response.text


@pytest.mark.asyncio
@pytest.mark.parametrize("path", PAGINAS_CON_WHATSAPP)
async def test_todo_enlace_whatsapp_tiene_data_cta(path: str):
    html = await _get(path)
    anclas = _anclas_whatsapp(html)
    sin_etiqueta = [a.get("href") for a in anclas if not a.get("data-cta")]
    assert sin_etiqueta == [], f"{path}: enlaces de WhatsApp sin data-cta: {sin_etiqueta}"


@pytest.mark.asyncio
async def test_fab_tiene_etiqueta_botón_flotante():
    html = await _get("/")
    etiquetas = [a.get("data-cta") for a in _anclas_whatsapp(html) if "c-whatsapp-fab" in (a.get("class") or "")]
    assert etiquetas == ["botón flotante"]


@pytest.mark.asyncio
async def test_error_404_tiene_etiqueta_propia():
    html = await _get("/ruta-que-no-existe-para-404")
    etiquetas = [a.get("data-cta") for a in _anclas_whatsapp(html)]
    assert "pagina 404" in etiquetas


def test_planes_tienen_etiqueta_con_nombre_del_plan():
    template = obtener_entorno().get_template("partials/components/planes.html")
    planes = crear_data_service().get_planes()
    data: dict[str, Any] = {
        "eyebrow": "Servicios",
        "title": "Servicios de Ingeniería",
        "subtitle": "Subtítulo",
        "plans": planes,
        "note": None,
    }
    modulo: Any = template.module
    html = str(modulo.planes(data, "541156297160", show_header=True))
    anclas = [a for a in _anclas_whatsapp(html) if a.get("data-cta") == "plan"]
    assert anclas, "no hay enlaces de plan con data-cta='plan' en planes.html"
    assert all(a.get("data-landing") for a in anclas)
