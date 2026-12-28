"""tests/e2e/test_og_image_raster.py — og:image y twitter:image siempre PNG o JPEG de 1200×630.

Facebook, LinkedIn, X y WhatsApp no renderizan SVG en og:image, y el soporte de WebP
es irregular. Toda página (las 53 del sitemap y los cursos de alumnos, que también
se comparten) tiene que declarar una og:image raster que exista en static/ y mida
1200×630, con og:image:width, og:image:height y og:image:alt.
"""

import re
import struct
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.urls_seo import OG_POR_DEFECTO, og_raster


def _meta(html: str, clave: str) -> str | None:
    m = re.search(rf"<meta (?:property|name)=[\"']{re.escape(clave)}[\"'] content=[\"']([^\"']*)[\"']", html)
    return m.group(1) if m else None


def _dimensiones(archivo: Path) -> tuple[int, int]:
    datos = archivo.read_bytes()
    if datos[:8] == b"\x89PNG\r\n\x1a\n":
        ancho, alto = struct.unpack(">II", datos[16:24])
        return int(ancho), int(alto)
    assert datos[:2] == b"\xff\xd8", f"{archivo} no es PNG ni JPEG"
    i = 2
    while i < len(datos):
        marcador = datos[i + 1]
        largo = int(struct.unpack(">H", datos[i + 2 : i + 4])[0])
        if marcador in (0xC0, 0xC1, 0xC2):
            alto, ancho = struct.unpack(">HH", datos[i + 5 : i + 9])
            return int(ancho), int(alto)
        i += 2 + largo
    raise AssertionError(f"{archivo}: JPEG sin marcador SOF")


async def _rutas(ac: AsyncClient) -> list[str]:
    locs: list[str] = re.findall(r"<loc>(.*?)</loc>", (await ac.get("/sitemap.xml")).text)
    rutas: list[str] = [urlsplit(u).path or "/" for u in locs]
    rutas += [f"/cursos/{c.slug}" for c in crear_data_service().get_cursos() if c.academic_only]
    return rutas


@pytest.mark.asyncio  # type: ignore
async def test_og_image_raster_de_1200x630_en_todas_las_paginas() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        rutas = await _rutas(ac)
        assert len(rutas) > 53
        for ruta in rutas:
            html = (await ac.get(ruta)).text
            og = _meta(html, "og:image")
            tw = _meta(html, "twitter:image")
            assert og and og == tw, f"{ruta}: og:image {og} / twitter:image {tw}"
            path = urlsplit(og).path
            assert re.search(r"\.(png|jpe?g)$", path), f"{ruta}: og:image no es PNG ni JPEG: {og}"
            archivo = Path(path.lstrip("/"))
            assert archivo.is_file(), f"{ruta}: no existe {archivo} (correr scripts/build_og_images.py)"
            assert _dimensiones(archivo) == (1200, 630), f"{ruta}: {archivo}"
            assert _meta(html, "og:image:width") == "1200", ruta
            assert _meta(html, "og:image:height") == "630", ruta
            assert _meta(html, "og:image:alt"), f"{ruta}: sin og:image:alt"
            tipo = "image/png" if path.endswith(".png") else "image/jpeg"
            assert _meta(html, "og:image:type") == tipo, ruta


def test_og_raster_mapea_svg_y_webp() -> None:
    assert og_raster("/static/media/medidor-energia.svg") == "/static/og/medidor-energia.png"
    assert og_raster("https://datamaq.com.ar/static/og-default.webp") == "/static/og/og-default.jpg"
    assert og_raster("/static/og/x.png") == "/static/og/x.png"
    assert og_raster("/static/og/x.JPG") == "/static/og/x.JPG"
    assert og_raster("/static/media/cursos/og-curso-sin-imagen.webp") == OG_POR_DEFECTO
    assert og_raster("/static/media/x.gif") == OG_POR_DEFECTO
    assert og_raster(None) == OG_POR_DEFECTO


def test_cada_fuente_tiene_su_raster_generado() -> None:
    """Si se agrega o cambia una og_image SVG o WebP, hay que correr scripts/build_og_images.py."""
    import sys

    sys.path.insert(0, "scripts")
    from build_og_images import svgs_usadas_como_og, webps_og  # type: ignore[import-not-found]

    fuentes: list[Path] = [*svgs_usadas_como_og(Path("data")), *webps_og()]  # type: ignore[reportUnknownVariableType]
    assert fuentes
    for fuente in fuentes:
        raster = Path(og_raster("/" + fuente.as_posix()).lstrip("/"))
        assert raster != Path(OG_POR_DEFECTO.lstrip("/")) or fuente.stem == "og-default", f"falta el raster de {fuente}"
        assert raster.is_file() and _dimensiones(raster) == (1200, 630), raster


@pytest.mark.asyncio  # type: ignore
async def test_og_image_versionada_por_hash_del_archivo() -> None:
    """?v= con el hash del archivo: cambia solo si cambia esa imagen (compatible con immutable)."""
    import hashlib

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        for ruta in ("/", "/guias/medir-oee-real-sin-tocar-el-plc"):
            html = (await ac.get(ruta)).text
            og = _meta(html, "og:image")
            assert og, ruta
            partes = urlsplit(og)
            esperado = hashlib.sha256(Path(partes.path.lstrip("/")).read_bytes()).hexdigest()[:12]
            assert partes.query == f"v={esperado}", f"{ruta}: {og}"
            assert _meta((await ac.get(ruta)).text, "og:image") == og, "la versión tiene que ser determinística"


def test_con_version_no_toca_rutas_que_no_son_archivos() -> None:
    from src.infrastructure.plantillas.urls_seo import con_version

    assert con_version("/static/og/no-existe.png") == "/static/og/no-existe.png"
    assert con_version("https://www.linkedin.com/x.png") == "https://www.linkedin.com/x.png"
    assert con_version("/static/og/og-default.jpg").startswith("/static/og/og-default.jpg?v=")
