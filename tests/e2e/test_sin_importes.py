"""tests/e2e/test_sin_importes.py — Ninguna página publicada muestra un importe (#317, política «A cotizar»)."""

import re
from html import unescape

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

BASE = "https://datamaq.com.ar"
IMPORTE = re.compile(r"(?:\$|\bARS|\bUSD|\bU\$S)\s?\d[\d.,]*|\b\d[\d.,]*\s?(?:ARS|USD|pesos)\b", re.IGNORECASE)


@pytest.mark.parametrize("texto", ["$111.111", "+$ 11", "ARS 111", "111.111 ARS", "111 pesos", "US$ 11"])
def test_el_patron_reconoce_un_importe(texto: str) -> None:
    assert IMPORTE.search(texto)


@pytest.mark.asyncio
async def test_ninguna_pagina_del_sitemap_muestra_un_importe() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as client:
        urls = re.findall(r"<loc>([^<]+)</loc>", (await client.get("/sitemap.xml")).text)
        assert len(urls) > 30
        hallados: dict[str, list[str]] = {}
        for url in urls:
            respuesta = await client.get(url.removeprefix(BASE) or "/")
            assert respuesta.status_code == 200, url
            # «$0» dice que algo no se cobra: no es un precio de la lista.
            importes = [i for i in IMPORTE.findall(unescape(respuesta.text)) if re.search(r"[1-9]", i)]
            if importes:
                hallados[url] = importes[:5]
    assert hallados == {}
