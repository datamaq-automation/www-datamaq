"""tests/e2e/test_smoke_home_components.py — Pruebas de humo: verifican que los componentes clave del home están presentes en el HTML renderizado.

Estas pruebas usan la app real con sus dependencias de datos (no mocks),
lo que las hace más sensibles a regresiones de UI que los tests unitarios.
"""

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app


@pytest.mark.asyncio
async def test_home_renders_with_all_key_sections():
    """Verifica que la home contiene todos los componentes clave post-refactorización."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")

    assert response.status_code == 200
    html = response.text

    # Hero
    assert "Asesoramiento Energético" in html or "Ingeniería de Datos" in html
    assert "Retrofit IoT" in html

    # Los tres idiomas se cuentan una sola vez, en el encabezado; la franja que los repetía queda en localidades (#279).
    assert "c-home-proof-strip" not in html
    assert "Ves el consumo desde el celular" in html
    assert "Y los enseño" in html

    # Servicios
    assert "Telemetría Energética" in html or "Auditoría Energética" in html or "Asesoramiento Energético" in html
    assert "Retrofit IoT" in html
    assert "Consultoría en Gestión de la Energía" in html
    assert "Xubio" not in html

    # Process
    assert "c-home-process" in html
    assert "Relevamiento" in html
    assert "Diagnóstico" in html
    assert "Instalación" in html or "Integración" in html or "Ejecución" in html

    # Profile / manifiesto
    assert "sin industria no hay desarrollo social" in html
    assert "Ingeniería de datos: de la planta a la oficina" in html or "Ingeniería de datos" in html

    # Casos section
    assert "c-home-casos" in html

    # Cursos section
    assert "c-home-cursos" in html
    assert "Formación para la reconversión productiva" in html

    # FAQ
    assert "c-home-faq" in html

    # Contact
    assert "Conectá la producción, la energía y los tableros de tu planta. Arranquemos." in html


@pytest.mark.asyncio
async def test_home_no_prohibited_content():
    """Verifica que NO hay referencias a Vaca Muerta, Oil & Gas ni Neuquén en la home."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")

    assert response.status_code == 200
    html = response.text

    prohibited = [
        "Vaca Muerta",
        "Oil &amp; Gas",
        "yacimiento",
        "Cuenca Neuquina",
        "Neuquén Capital",
        "Xubio",
    ]
    for term in prohibited:
        assert term not in html, f"Término prohibido '{term}' encontrado en la home"


@pytest.mark.asyncio
async def test_home_json_ld_valid():
    """Verifica que el JSON-LD de la home es sintácticamente válido."""
    import json
    import re

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")

    assert response.status_code == 200
    html = response.text

    pattern = re.compile(r'<script\s+type=["\']application/ld\+json["\']\s*>(.*?)</script>', re.DOTALL)
    blocks = pattern.findall(html)
    assert len(blocks) > 0, "No se encontraron bloques JSON-LD en la home"

    for block in blocks:
        try:
            json.loads(block.strip())
        except json.JSONDecodeError as e:
            pytest.fail(f"JSON-LD inválido: {block[:200]}... Error: {e}")


@pytest.mark.asyncio
async def test_service_automatizacion_linked_to_caso():
    """Verifica que el servicio de automatización linkea al caso de cooperativa de empaques."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")

    assert response.status_code == 200
    html = response.text

    # El caso_slug "cooperativa-empaques-eficiencia-vision-40" debe estar referenciado
    assert "cooperativa-empaques-eficiencia-vision-40" in html


@pytest.mark.asyncio
async def test_casos_detail_renders_all_fields():
    """Verifica que el detalle del caso de empaques renderiza los campos clave."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/casos/cooperativa-empaques-eficiencia-vision-40")

    assert response.status_code == 200
    html = response.text

    assert "Planta de Empaques" in html or "empaques" in html.lower()
    assert "visión artificial" in html.lower() or "iot" in html.lower()


@pytest.mark.asyncio
async def test_all_casos_pages_render():
    """Verifica que todos los casos listados renderizan sin error."""
    from src.infrastructure.composicion.content import crear_data_service

    service = crear_data_service()
    casos = service.get_casos()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        for caso in casos:
            response = await ac.get(f"/casos/{caso.slug}")
            assert response.status_code == 200, f"Error en /casos/{caso.slug}"
            assert caso.title[:30] in response.text, f"Título no encontrado en /casos/{caso.slug}"


@pytest.mark.asyncio
async def test_home_renders_normas_rectoras_y_posicionamiento_industrial():
    """Verifica que la home incorpora la tríada de normas rectoras y el respaldo técnico B2B (Épico #31)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")

    assert response.status_code == 200
    html = response.text

    # Posicionamiento institucional
    assert "Ingeniería electromecánica" in html or "ingeniería electromecánica" in html
    assert "montaje industrial" in html

    # Normas de referencia: ISO 50001 solo como metodología alineada; ISO 9001 no se afirma (#242)
    assert "ISO 50001" in html
    assert "ISO 9001" not in html
    assert "ISO/IEC 27001" not in html  # la home no afirma certificación 27001 (el repo no tiene)

    # Bonificación de FastMCP y telemetría
    assert "FastMCP" in html
    assert "bonificados" in html.lower()


@pytest.mark.asyncio
async def test_home_formulario_selector_b2b():
    """Verifica que el formulario de la home renderiza las 4 opciones de calificación B2B (Épico #31)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")

    assert response.status_code == 200
    html = response.text

    assert "Montaje y Mantenimiento Electromecánico en Baja Tensión / Tableros TGBT" in html
    assert "Bajada de Datos de Producción a PC Local / Servidor / ERP (Sin cambiar PLC)" in html
    assert "Auditoría de Calidad de Red (IEEE 519) / Recategorización CSC" in html
    assert "Instalación y Puesta en Marcha de Medidores SmartPlus / Transformadores de Intensidad" in html
