"""tests/e2e/test_planes_section.py — Pruebas de la ausencia de planes en el home y redirección 301 de /pricing."""

from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.motor import obtener_entorno

WHATSAPP_PHONE = "541156297160"


@pytest.mark.asyncio
async def test_home_sin_seccion_planes():
    """Verifica que la home ya no incluye la sección de planes (despeje de billing)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")

    assert response.status_code == 200
    html = response.text

    assert 'id="planes"' not in html
    assert "c-home-planes" not in html


@pytest.mark.asyncio
async def test_pricing_endpoint_redirects_301_to_home():
    """Verifica que el endpoint /pricing redirija 301 a la home (Fase 2 Épico #31)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/pricing")

    assert response.status_code == 301
    assert response.headers["location"] in ["/", "http://test/"]


def test_planes_template_renders_tiers():
    """Verifica que el componente de planes renderice correctamente el catálogo de planes.yaml."""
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
    html = str(modulo.planes(data, WHATSAPP_PHONE, show_header=True))

    assert "Plataforma Cloud DataMaq" not in html
    assert "Instalación de Hardware Powermeter" in html
    assert "Consultoría y Auditoría Energética" in html
    assert "Adecuación de Sub-medición y Prorrateo para Predios y Parques" in html
    assert "Elaboración de Planos Eléctricos" in html
    assert "Tele-Peritaje Forense Documental de Facturas" in html
    assert "Capacitaciones Corporativas In-Company Virtuales" in html
    assert "A cotizar" in html
    assert "Telemetría en vivo y Asistente de IA" in html
    assert "Claude en la Web y Desktop" in html
    assert "Pactar Digital" in html
    assert "Cero Multas" in html
    assert "Control de Picos" in html
    assert "Fábrica 4.0" in html
    assert "Suscripción DataMaq" not in html
    assert "Abono mensual" not in html
    assert "suscriptor" not in html.lower()
    assert "de por vida" not in html
    assert "25% OFF" not in html
    assert "Banco Provincia" not in html
    assert "Vitrina" not in html
    assert "Ver demo en vivo" not in html
    assert "guest=true" not in html
    assert f"wa.me/{WHATSAPP_PHONE}?text=" in html


@pytest.mark.asyncio
async def test_home_faq_sin_instalacion_software():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")

    assert response.status_code == 200
    html = response.text

    assert "¿Tengo que instalar algún programa o software en mi computadora para usar la IA?" in html
    assert "claude.ai" in html
    assert "No requiere instalar ejecutables" in html
