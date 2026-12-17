"""tests/e2e/test_landing_routes.py"""

import re

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app


@pytest.mark.asyncio
async def test_landing_calidad_energia_200():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.get("/landing/calidad-energia")
        assert response.status_code == 200
        text = response.text
        # Título y Subtítulo readecuados
        assert "Auditorías de Calidad de Energía, Armónicos IEEE 519 y Recategorización CSC" in text
        assert "IEEE 519" in text
        assert "ENRE 303/2025" in text
        assert "THD" in text
        # Atributos de tracking y CTAs B2B
        assert 'data-landing="calidad-energia"' in text
        assert "contact_whatsapp_b2b" in text
        assert "generate_lead_industrial" in text
        assert "form-calidad-energia" in text
        # SEO y Schemas
        assert "ElectricalContractor" not in text
        assert "#organization" in text  # Service con provider por @id (#117)
        assert "Schema.org" in text or "application/ld+json" in text
        assert "canonical" in text
        assert "https://datamaq.com.ar/landing/calidad-energia" in text


@pytest.mark.asyncio
async def test_landing_calidad_energia_html_redirect():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get("/landing/calidad-energia.html")
        assert response.status_code == 301
        assert response.headers["location"] == "/landing/calidad-energia"


@pytest.mark.asyncio
async def test_calidad_energia_canonical_redirect():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get("/calidad-energia")
        assert response.status_code == 301
        assert response.headers["location"] == "/landing/calidad-energia"


@pytest.mark.asyncio
async def test_landing_telemetria_industrial_200():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.get("/landing/telemetria-industrial")
        assert response.status_code == 200
        text = response.text
        assert "Telemetría y Adquisición de Datos" in text
        # Telemetría y Servidor MCP bonificados de cortesía (sin venta de software ni SaaS)
        assert "bonificados" in text.lower()
        assert "Claude" in text
        assert "sin programas instalados" in text
        assert "Plan Free" not in text
        assert "Plan PRO" not in text
        assert "Suscripción" not in text
        assert "de por vida" not in text
        assert 'data-component="contact-form"' in text or "landing-nombre" in text
        assert "Schema.org" in text or "application/ld+json" in text
        assert "canonical" in text
        assert "https://datamaq.com.ar/landing/telemetria-industrial" in text


@pytest.mark.asyncio
async def test_landing_telemetria_industrial_html_redirect():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get("/landing/telemetria-industrial.html")
        assert response.status_code == 301
        assert response.headers["location"] == "/landing/telemetria-industrial"


@pytest.mark.asyncio
async def test_landing_planos_electricos_200():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.get("/landing/planos-electricos")
        assert response.status_code == 200
        text = response.text
        assert "Planos Eléctricos Industriales" in text
        assert "AEA 90364" in text
        assert "form-planos" in text
        assert "canonical" in text
        assert "https://datamaq.com.ar/landing/planos-electricos" in text


@pytest.mark.asyncio
async def test_landing_planos_electricos_html_redirect():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get("/landing/planos-electricos.html")
        assert response.status_code == 301
        assert response.headers["location"] == "/landing/planos-electricos"


@pytest.mark.asyncio
async def test_landing_bancos_capacitores_retirada_410():
    """Las URLs de bancos de capacitores responden 410 Gone tras el retiro de factor de potencia."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        for ruta in ("/landing/bancos-capacitores", "/landing/bancos-capacitores.html", "/bancos-capacitores"):
            response = await client.get(ruta)
            assert response.status_code == 410, f"Se esperaba 410 en {ruta}, fue {response.status_code}"


@pytest.mark.asyncio
async def test_landing_obras_montaje_200():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.get("/landing/montaje-electromecanico-bt")
        assert response.status_code == 200
        text = response.text
        # Título y subtítulo
        assert "Montaje y Mantenimiento Electromecánico en Baja Tensión" in text
        assert "AEA 90364" in text
        assert "Powermeter" in text
        # Atributos de tracking y CTAs B2B
        assert 'data-landing="montaje-electromecanico-bt"' in text
        assert "contact_whatsapp_b2b" in text
        assert "generate_lead_industrial" in text
        assert "form-obras-montaje" in text
        # SEO y Schemas
        assert "ElectricalContractor" not in text
        assert "#organization" in text  # Service con provider por @id (#117)
        assert "Schema.org" in text or "application/ld+json" in text
        assert "canonical" in text
        assert "https://datamaq.com.ar/landing/montaje-electromecanico-bt" in text


@pytest.mark.asyncio
async def test_landing_obras_montaje_html_redirect():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get("/landing/montaje-electromecanico-bt.html")
        assert response.status_code == 301
        assert response.headers["location"] == "/landing/montaje-electromecanico-bt"


@pytest.mark.asyncio
async def test_obras_montaje_canonical_redirect():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get("/montaje-electromecanico-bt")
        assert response.status_code == 301
        assert response.headers["location"] == "/landing/montaje-electromecanico-bt"


@pytest.mark.asyncio
async def test_landing_eficiencia_energetica_200():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.get("/landing/eficiencia-energetica")
        assert response.status_code == 200
        text = response.text
        # Título y Subtítulo
        assert "Consultoría en Eficiencia Energética y Gestión de la Energía ISO 50001" in text
        assert "ISO 50001" in text
        assert "Línea de Base" in text or "EnB" in text
        assert "EnPI" in text or "SEC" in text
        # Atributos de tracking y CTAs B2B
        assert 'data-landing="eficiencia-energetica"' in text
        assert "contact_whatsapp_b2b" in text
        assert "generate_lead_industrial" in text
        assert "form-eficiencia-energetica" in text
        # SEO y Schemas
        assert "Schema.org" in text or "application/ld+json" in text
        assert "canonical" in text
        assert "https://datamaq.com.ar/landing/eficiencia-energetica" in text


@pytest.mark.asyncio
async def test_landing_eficiencia_energetica_html_redirect():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get("/landing/eficiencia-energetica.html")
        assert response.status_code == 301
        assert response.headers["location"] == "/landing/eficiencia-energetica"


@pytest.mark.asyncio
async def test_eficiencia_energetica_canonical_redirect():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get("/eficiencia-energetica")
        assert response.status_code == 301
        assert response.headers["location"] == "/landing/eficiencia-energetica"


@pytest.mark.asyncio
async def test_sitemap_includes_landings():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.get("/sitemap.xml")
        assert response.status_code == 200
        text = response.text
        assert "<loc>https://datamaq.com.ar/landing/calidad-energia</loc>" in text
        assert "<loc>https://datamaq.com.ar/landing/telemetria-industrial</loc>" in text
        assert "<loc>https://datamaq.com.ar/landing/planos-electricos</loc>" in text
        assert "<loc>https://datamaq.com.ar/landing/bancos-capacitores</loc>" not in text
        assert "<loc>https://datamaq.com.ar/landing/montaje-electromecanico-bt</loc>" in text
        assert "<loc>https://datamaq.com.ar/landing/eficiencia-energetica</loc>" in text


@pytest.mark.asyncio
async def test_pricing_and_planes_redirect_301_to_home():
    """Verifica que las rutas /pricing y /planes redirijan permanentemente (301) a la home /."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        res_pricing = await client.get("/pricing")
        assert res_pricing.status_code == 301
        assert res_pricing.headers["location"] in ["/", "https://datamaq.com.ar/"]

        res_planes = await client.get("/planes")
        assert res_planes.status_code == 301
        assert res_planes.headers["location"] in ["/", "https://datamaq.com.ar/"]


@pytest.mark.asyncio
async def test_landings_sem_hero_form_cta_and_whatsapp_escape():
    """Valida la estrategia híbrida de CTAs en las landings SEM:
    - Formulario como CTA principal en Hero (#formulario)
    - Botón secundario de WhatsApp de escape con copy específico
    - Captura de geolocalización Zona Norte GBA
    """
    landings = [
        "/landing/calidad-energia",
        "/landing/telemetria-industrial",
        "/landing/planos-electricos",
        "/landing/montaje-electromecanico-bt",
        "/landing/eficiencia-energetica",
    ]
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        for route in landings:
            response = await client.get(route)
            assert response.status_code == 200
            text = response.text

            # 1. Enlace principal de Hero apunta al formulario
            assert 'href="#formulario"' in text, f"Falta enlace #formulario en Hero de {route}"

            # 2. Botón secundario discreto de WhatsApp de escape
            assert "¿Preferís consultar directo? Escribinos por WhatsApp" in text, (
                f"Falta copy de escape de WhatsApp en {route}"
            )

            # 3. Metadato de geolocalización Zona Norte GBA en el formulario
            assert 'data-localidad="Zona Norte GBA"' in text, (
                f"Falta data-localidad='Zona Norte GBA' en formulario de {route}"
            )


@pytest.mark.asyncio
async def test_footer_and_home_link_to_all_six_technical_landings():
    """Verifica que la Home y el Footer institucional enlacen internamente
    a las 6 landings técnicas B2B para eliminar páginas huérfanas y transferir PageRank.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.get("/")
        assert response.status_code == 200
        text = response.text

        landings = [
            "/landing/eficiencia-energetica",
            "/landing/montaje-electromecanico-bt",
            "/landing/calidad-energia",
            "/landing/planos-electricos",
            "/landing/telemetria-industrial",
            "/landing/adquisicion-datos-produccion",
        ]
        for landing in landings:
            assert f'href="{landing}"' in text, f"Falta enlace interno hacia {landing} en la home/footer"

        # Validar grupo explícito en Footer
        assert "Servicios Industriales" in text
        assert "Catálogo Técnico B2B" in text


@pytest.mark.asyncio
async def test_landing_adquisicion_datos_produccion_200():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.get("/landing/adquisicion-datos-produccion")
        assert response.status_code == 200
        text = response.text
        assert "Bajada de Datos de Producción a PC Local" in text
        assert 'data-landing="adquisicion-datos-produccion"' in text
        assert 'data-lead-event="generate_lead_industrial"' in text
        assert "contact_whatsapp_b2b" in text
        assert "#organization" in text
        assert "https://datamaq.com.ar/landing/adquisicion-datos-produccion" in text


@pytest.mark.asyncio
async def test_landing_adquisicion_datos_produccion_html_redirect():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        response = await client.get("/landing/adquisicion-datos-produccion.html")
        assert response.status_code == 301
        assert response.headers["location"] == "/landing/adquisicion-datos-produccion"


@pytest.mark.asyncio
async def test_landing_electronica_industrial_grafica_papelera_200():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        response = await client.get("/landing/electronica-industrial-grafica-papelera")
        assert response.status_code == 200
        text = response.text
        text_lower = text.lower()
        assert "Electrónica industrial y automatización para plantas gráficas y papeleras" in text
        assert 'data-landing="electronica-industrial-grafica-papelera"' in text
        assert 'data-lead-event="generate_lead_industrial"' in text
        assert "Zona Norte GBA" in text
        assert '"@type": "Service"' in text
        assert "#organization" in text
        assert "https://datamaq.com.ar/landing/electronica-industrial-grafica-papelera" in text
        # 4 servicios y 8 líneas de maquinaria
        for term in [
            "Retrofit y automatización",
            "Instalación y montaje",
            "Investigación de mercado exterior",
            "Reparación de electrónica industrial",
            "Offset",
            "Flexografía",
            "Hornos",
            "Guillotinas",
            "Troqueladoras",
            "Corrugadoras",
            "Rebobinadoras",
            "Confeccionadoras",
        ]:
            assert term in text, f"Falta '{term}' en la landing"
        # CTA Opción B y veracidad (sin precios fijos ni capacitores)
        assert "Evaluación inicial 100 % online" in text
        assert "mailto:info@datamaq.com.ar" in text
        assert "bancos de capacitores" not in text_lower
        assert not re.search(r"\bars\b", text_lower)
        assert not re.search(r"\$\s?\d", text)


@pytest.mark.asyncio
async def test_landing_electronica_industrial_grafica_papelera_html_redirect_y_sitemap():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar", follow_redirects=False) as client:
        resp_redir = await client.get("/landing/electronica-industrial-grafica-papelera.html")
        assert resp_redir.status_code == 301
        assert resp_redir.headers["location"] == "/landing/electronica-industrial-grafica-papelera"

        resp_sitemap = await client.get("/sitemap.xml")
        assert resp_sitemap.status_code == 200
        assert "https://datamaq.com.ar/landing/electronica-industrial-grafica-papelera" in resp_sitemap.text
