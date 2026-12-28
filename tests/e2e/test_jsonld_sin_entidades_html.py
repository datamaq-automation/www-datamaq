"""tests/e2e/test_jsonld_sin_entidades_html.py — JSON-LD sin entidades HTML (#117).

Dentro de <script type="application/ld+json"> el navegador no decodifica entidades:
Google lee "&amp;" o "&lt;" literal. Pasa cuando un valor se interpola con el
autoescape de Jinja ({{ valor }}) en lugar de `| tojson`.

El test de #138 no lo detectó porque solo miraba headline de TechArticle y name y
description de algunos tipos. Este revisa el texto crudo de TODOS los bloques, en todas
las páginas públicas, y además parsea cada bloque con json.loads.
"""

import json
import re

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app

_ENTIDAD = re.compile(r"&(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);")


@pytest.mark.asyncio  # type: ignore
async def test_ningun_bloque_ld_json_tiene_entidades_html_y_todos_parsean() -> None:
    errores: list[str] = []
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        locs: list[str] = re.findall(r"<loc>https://datamaq\.com\.ar(.*?)</loc>", (await ac.get("/sitemap.xml")).text)
        rutas = [loc or "/" for loc in locs]
        rutas += [f"/cursos/{c.slug}" for c in crear_data_service().get_cursos() if c.academic_only]
        rutas += ["/cursos/instructor/agustin-bustos"]
        for ruta in rutas:
            html = (await ac.get(ruta)).text
            bloques: list[str] = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
            assert bloques, f"{ruta}: sin JSON-LD"
            for bloque in bloques:
                json.loads(bloque)  # falla con el detalle si el bloque no es JSON válido
                for m in _ENTIDAD.finditer(bloque):
                    errores.append(f"{ruta}: {m.group(0)} en …{bloque[max(0, m.start() - 50) : m.end() + 20]!r}")
    assert not errores, "\n".join(errores[:20]) + f"\n({len(errores)} en total)"
