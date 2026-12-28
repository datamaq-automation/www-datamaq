"""tests/e2e/test_og_tarjetas.py — Imagen para compartir propia en las páginas del foco (datamaq#264)."""

import html as html_lib
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app

RUTAS = [
    "/landing/electronica-industrial-grafica-papelera",
    "/industria/grafica",
    "/industria/papelera",
    "/guias/guia-calculo-potencia-contratada-t2-t3",
    "/landing/factor-potencia",
    "/landing/control-demanda",
    "/landing/instalacion-powermeter",
    "/guias/limpieza-condensador-aire-acondicionado",
]


def _meta(pagina: str, clave: str) -> str:
    encontrado = re.search(rf"<meta (?:property|name)='{clave}' content='([^']*)'", pagina)
    assert encontrado, clave
    return html_lib.unescape(encontrado.group(1))


@pytest.mark.asyncio  # type: ignore
async def test_cada_pagina_del_foco_emite_su_propia_imagen() -> None:
    tarjetas = crear_data_service().get_tarjetas_og().tarjetas
    assert sorted(tarjetas) == sorted(RUTAS)
    imagenes: set[str] = set()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        for ruta, tarjeta in tarjetas.items():
            pagina = (await ac.get(ruta)).text
            og = urlsplit(_meta(pagina, "og:image")).path
            archivo = Path(og.lstrip("/"))

            assert og == tarjeta.imagen, ruta
            assert urlsplit(_meta(pagina, "twitter:image")).path == og, ruta
            assert _meta(pagina, "og:image:alt") == tarjeta.titulo, ruta
            assert _meta(pagina, "twitter:image:alt") == tarjeta.titulo, ruta
            assert archivo.is_file() and archivo.stat().st_size < 300 * 1024, archivo
            h1 = re.search(r"<h1[^>]*>(.*?)</h1>", pagina, re.DOTALL)
            assert h1 and " ".join(html_lib.unescape(h1.group(1)).split()).startswith(tarjeta.titulo), ruta
            imagenes.add(og)
    assert len(imagenes) == len(RUTAS)
