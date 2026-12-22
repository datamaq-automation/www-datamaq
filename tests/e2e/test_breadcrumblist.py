"""tests/e2e/test_breadcrumblist.py

Valida el contrato de BreadcrumbList sobre las URLs del sitemap (Issue #110):
- Cada página pública (salvo la raíz '/') debe tener exactamente un BreadcrumbList.
- Posiciones consecutivas comenzando en 1.
- URLs 'item' absolutas que respondan 200 OK.
- El último ítem de migas coincide con la URL canónica.
- Nombres de migas como texto plano sin entidades HTML (&lt;, &gt;, &amp;) ni repeticiones erróneas.
"""

import json
import re
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app
from tests.unit.soporte.sitemap_datos import rutas_del_sitemap


def _extract_breadcrumbs(html_text: str) -> list[dict[str, Any]]:
    """Extrae todos los objetos BreadcrumbList de los bloques JSON-LD (raíz o @graph)."""
    breadcrumbs: list[dict[str, Any]] = []
    scripts = re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html_text,
        re.DOTALL | re.IGNORECASE,
    )
    for script in scripts:
        raw = script.strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue

        if isinstance(data, dict):
            if data.get("@type") == "BreadcrumbList":
                breadcrumbs.append(data)
            if "@graph" in data and isinstance(data["@graph"], list):
                for node in data["@graph"]:
                    if isinstance(node, dict) and node.get("@type") == "BreadcrumbList":
                        breadcrumbs.append(node)
    return breadcrumbs


@pytest.mark.asyncio  # type: ignore
async def test_breadcrumblist_en_todas_las_urls_del_sitemap() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://datamaq.com.ar") as client:
        resp_sitemap = await client.get("/sitemap.xml")
        assert resp_sitemap.status_code == 200
        urls = re.findall(r"<loc>(.*?)</loc>", resp_sitemap.text)
        assert len(urls) == len(rutas_del_sitemap())

        rutas = [re.sub(r"^https?://[^/]+", "", u) or "/" for u in urls]

        for ruta in rutas:
            resp = await client.get(ruta)
            assert resp.status_code == 200, f"Error al cargar {ruta}: {resp.status_code}"

            if ruta == "/":
                continue

            breadcrumbs = _extract_breadcrumbs(resp.text)
            assert len(breadcrumbs) == 1, f"{ruta}: esperaba 1 BreadcrumbList, encontré {len(breadcrumbs)}"

            b_list = breadcrumbs[0]
            items = b_list.get("itemListElement", [])
            assert len(items) >= 2, f"{ruta}: BreadcrumbList debe tener al menos 2 niveles, tiene {len(items)}"

            # Verificar canonical
            match_canonical = re.search(r'<link[^>]*rel=["\']canonical["\'][^>]*href=["\'](.*?)["\']', resp.text)
            assert match_canonical, f"{ruta} no tiene canonical link"
            canonical_url = match_canonical.group(1)

            for idx, item in enumerate(items, start=1):
                pos = item.get("position")
                assert pos == idx, f"{ruta}: posición esperada {idx}, obtenida {pos}"

                name = item.get("name", "")
                assert name, f"{ruta}: ítem en pos {idx} sin name"
                assert "&lt;" not in name, f"{ruta}: name contiene &lt; ({name})"
                assert "&gt;" not in name, f"{ruta}: name contiene &gt; ({name})"
                assert "&amp;" not in name, f"{ruta}: name contiene &amp; ({name})"
                assert "Industria Industria" not in name, f"{ruta}: repetición detectada en name: {name}"

                item_url = item.get("item", "")
                assert item_url.startswith("https://") or item_url.startswith("http://"), (
                    f"{ruta}: item URL no es absoluta: {item_url}"
                )

                # El último ítem debe coincidir con el canonical
                if idx == len(items):
                    assert item_url == canonical_url, (
                        f"{ruta}: último ítem ({item_url}) no coincide con canonical ({canonical_url})"
                    )

                # Validar que responda 200
                sub_path = re.sub(r"^https?://[^/]+", "", item_url) or "/"
                resp_item = await client.get(sub_path)
                assert resp_item.status_code == 200, (
                    f"{ruta}: ítem en pos {idx} ({item_url}) respondió {resp_item.status_code}"
                )
