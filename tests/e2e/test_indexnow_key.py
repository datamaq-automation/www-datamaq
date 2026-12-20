"""tests/e2e/test_indexnow_key.py — Archivo de clave de IndexNow en /<clave>.txt (issue #261).

La clave sale de data/config/indexnow.yaml, que es la única fuente. La ruta responde con la clave
como contenido, solo si coincide, y no le quita prioridad a los .txt fijos (robots, llms).
"""

from pathlib import Path

import pytest
import yaml  # type: ignore
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

BASE = "https://datamaq.com.ar"
RUTA_CLAVE = Path(__file__).resolve().parent.parent.parent / "data" / "config" / "indexnow.yaml"


def _clave() -> str:
    datos: dict[str, str] = yaml.safe_load(RUTA_CLAVE.read_text(encoding="utf-8"))
    return datos["key"]


@pytest.mark.asyncio  # type: ignore
async def test_la_clave_se_sirve_como_texto_plano_con_su_propio_contenido() -> None:
    clave = _clave()
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as client:
        response = await client.get(f"/{clave}.txt")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert response.text == clave


@pytest.mark.asyncio  # type: ignore
async def test_otro_nombre_de_txt_responde_404() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as client:
        response = await client.get("/00000000000000000000000000000000.txt")

    assert response.status_code == 404


@pytest.mark.asyncio  # type: ignore
async def test_los_txt_fijos_no_quedan_tapados_por_la_clave() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as client:
        llms = await client.get("/llms.txt")
        robots = await client.get("/robots.txt")

    assert llms.status_code == 200
    assert "DataMaq" in llms.text
    assert robots.status_code == 200
    assert _clave() not in robots.text
