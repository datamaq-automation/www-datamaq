"""tests/e2e/test_og_image_existe.py

Toda og:image (y twitter:image) de las URLs del sitemap apunta a un archivo que
existe en static/. Un curso nuevo sin imagen propia tiene que declarar una
existente (p. ej. /static/og-default.webp) en su curso.yaml.
"""

import re
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.infrastructure.fastapi.app import app

BASE = "https://datamaq.com.ar"


@pytest.mark.asyncio  # type: ignore
async def test_og_image_del_sitemap_existe_en_static() -> None:
    faltantes: dict[str, list[str]] = {}
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as ac:
        sitemap = str((await ac.get("/sitemap.xml")).text)
        rutas = [re.sub(r"^https?://[^/]+", "", loc) or "/" for loc in re.findall(r"<loc>(.*?)</loc>", sitemap)]
        assert len(rutas) > 40
        for ruta in rutas:
            html = str((await ac.get(ruta)).text)
            imagenes = re.findall(
                r"""(?:property=['"]og:image['"]|name=['"]twitter:image['"]) content=['"]([^'"]+)['"]""", html
            )
            assert imagenes, f"{ruta} sin og:image"
            for imagen in set(imagenes):
                path = re.sub(r"^https?://[^/]+", "", imagen).split("?")[0]
                if not Path(path.lstrip("/")).is_file():
                    faltantes.setdefault(path, []).append(ruta)
    assert not faltantes, f"og:image inexistentes: {faltantes}"
