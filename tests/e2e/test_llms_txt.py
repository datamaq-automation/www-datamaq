"""tests/e2e/test_llms_txt.py"""

import json
import re
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app


@pytest.mark.asyncio  # type: ignore
async def test_llms_txt_endpoint_returns_200() -> None:
    """Verifica que el endpoint /llms.txt retorne 200 OK con texto Markdown válido."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/llms.txt")

    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    text = response.text
    assert "# DataMaq" in text
    assert "Powermeter" in text
    assert "ENRE 628/2024" not in text
    assert "+54 11 5629 7160" in text
    assert "Xubio" not in text
    # Sincronización canónica de endpoint MCP y especificación B2B (Fase 4 Épico #31)
    assert "https://api.datamaq.com.ar/mcp" in text
    assert "mcp.datamaq.com.ar" not in text
    assert "ARCA 332000" in text
    assert "ARCA 749009" in text
    assert "ARCA 475230" in text
    assert "FastMCP" in text
    # Verificaciones de enriquecimiento GEO & Fact-Density (Issue #73)
    assert "https://datamaq.com.ar/landing/bancos-capacitores" not in text
    assert "https://datamaq.com.ar/landing/calidad-energia" in text
    assert "https://datamaq.com.ar/landing/telemetria-industrial" in text
    assert "https://datamaq.com.ar/landing/adquisicion-datos-produccion" in text
    assert "https://datamaq.com.ar/landing/electronica-industrial-grafica-papelera" in text
    assert "PC local" in text
    assert "bancos de capacitores" not in text.lower()
    assert "cos φ" not in text.lower()
    assert "IEEE 519-2022" in text
    assert "Res. ENRE 303/2025" in text
    assert "WBS 5a" in text
    assert "A cotizar" in text


@pytest.mark.asyncio  # type: ignore
async def test_llms_full_txt_endpoint_returns_200() -> None:
    """Verifica que el endpoint /llms-full.txt retorne 200 OK con documentación técnica extendida."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/llms-full.txt")

    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    text = response.text
    assert "Powermeter SmartPlus" in text
    assert "Powermeter Gateway" in text
    assert "Powermeter Automate" in text
    assert "Xubio" not in text
    assert "Agustín Bustos" in text
    # Sincronización canónica de endpoint MCP y especificación B2B (Fase 4 Épico #31)
    assert "https://api.datamaq.com.ar/mcp" in text
    assert "mcp.datamaq.com.ar" not in text
    assert "ARCA 332000" in text
    assert "ARCA 749009" in text
    assert "ARCA 475230" in text
    assert "FastMCP" in text
    # Verificaciones de enriquecimiento GEO & Fact-Density (Issue #73)
    assert "https://datamaq.com.ar/landing/bancos-capacitores" not in text
    assert "https://datamaq.com.ar/landing/calidad-energia" in text
    assert "https://datamaq.com.ar/landing/telemetria-industrial" in text
    assert "https://datamaq.com.ar/landing/adquisicion-datos-produccion" in text
    assert "https://datamaq.com.ar/landing/electronica-industrial-grafica-papelera" in text
    assert "PC local" in text
    assert "bancos de capacitores" not in text.lower()
    assert "cos φ" not in text.lower()
    assert "IEEE 519-2022" in text
    assert "Res. ENRE 303/2025" in text
    assert "WBS 5a" in text
    assert "A cotizar" in text


@pytest.mark.asyncio  # type: ignore
async def test_robots_txt_allows_ai_bots() -> None:
    """Verifica que robots.txt incluya directivas para agentes de IA."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/robots.txt")

    assert response.status_code == 200
    text = response.text
    assert "User-agent: GPTBot" in text
    assert "User-agent: ClaudeBot" in text
    assert "User-agent: PerplexityBot" in text
    assert "Sitemap: https://datamaq.com.ar/sitemap.xml" in text


# D24 (2026-11-28): los llms*.txt no publican montos; la política es "A cotizar"
# (decisions/2026-11-21_politica-precios-a-cotizar-catalogo-web.md, repo padre).
_PATRON_MONTO: re.Pattern[str] = re.compile(r"\$\s?\d|\bARS\b|\bUSD\b|\bU\$S\b", re.IGNORECASE)


@pytest.mark.parametrize("ruta", ["static/llms.txt", "static/llms-full.txt"])
def test_llms_txt_sin_montos(ruta: str) -> None:
    """Falla si un llms*.txt vuelve a publicar un monto (D24, issue #98)."""
    lineas: list[str] = Path(ruta).read_text(encoding="utf-8").splitlines()
    con_monto: list[str] = [f"{n}: {linea}" for n, linea in enumerate(lineas, 1) if _PATRON_MONTO.search(linea)]
    assert con_monto == [], f"{ruta} publica montos:\n" + "\n".join(con_monto)


# --- Cobertura contra el sitemap (GEO, #117) ---------------------------------

_RE_URL_PROPIA = re.compile(r"https://datamaq\.com\.ar(/[^\s)\]>\"'#]*)?")
_EXTRA_PERMITIDAS = {"/", "/llms-full.txt"}


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("archivo", ["/llms.txt", "/llms-full.txt"])  # type: ignore
async def test_llms_cubre_landings_y_casos_y_solo_enlaza_urls_vivas(archivo: str) -> None:
    """Toda landing y todo caso del sitemap está en llms*.txt, y toda URL propia citada responde 200."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        locs: list[str] = re.findall(r"<loc>https://datamaq\.com\.ar(.*?)</loc>", (await ac.get("/sitemap.xml")).text)
        sitemap: set[str] = {loc or "/" for loc in locs}
        texto = (await ac.get(archivo)).text
        citadas: set[str] = {m.group(1) or "/" for m in _RE_URL_PROPIA.finditer(texto)}

        clave = {r for r in sitemap if r.startswith(("/landing/", "/casos/"))}
        assert clave, "el sitemap debería tener landings y casos"
        assert clave - citadas == set(), f"{archivo} no cita: {sorted(clave - citadas)}"
        assert citadas - sitemap - _EXTRA_PERMITIDAS == set(), f"{archivo} cita URLs fuera del sitemap"
        for ruta in sorted(citadas):
            resp = await ac.get(ruta, follow_redirects=False)
            assert resp.status_code == 200, f"{archivo}: {ruta} respondió {resp.status_code}"


def test_llms_txt_presenta_primero_el_foco_comercial() -> None:
    """El H1 y los enlaces del foco van antes que la suite de hardware (#261)."""
    for archivo, suite_titulo in (
        ("static/llms.txt", "Suite de Hardware Powermeter"),
        ("static/llms-full.txt", "Catálogo de Hardware Powermeter"),
    ):
        texto = Path(archivo).read_text(encoding="utf-8")
        assert "electrónica industrial" in texto.splitlines()[0].lower(), archivo
        suite = texto.index(suite_titulo)
        for ruta in ("/landing/electronica-industrial-grafica-papelera", "/industria/grafica", "/industria/papelera"):
            assert texto.index(f"https://datamaq.com.ar{ruta})") < suite, (archivo, ruta)
        assert "Visita Inicial" not in texto, archivo
        assert "Peritaje Técnico Inicial" not in texto, archivo


@pytest.mark.asyncio  # type: ignore
async def test_jsonld_organization_declara_el_foco() -> None:
    """El nodo Organization de la home encabeza con el foco comercial (#261)."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        html = (await ac.get("/")).text

    bloques = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]
    nodos = [n for b in bloques for n in b.get("@graph", [])]
    org = next(n for n in nodos if "Organization" in n.get("@type", []))
    assert "gráficas y papeleras" in org["knowsAbout"][0]
    assert "gráficas y papeleras" in org["hasOfferCatalog"]["itemListElement"][0]["itemOffered"]["name"]
