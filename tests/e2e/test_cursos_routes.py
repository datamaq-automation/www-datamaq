"""tests/e2e/test_cursos_routes.py — URLs viejas de cursos y lecciones.

Un 301 masivo a /cursos Google lo trata como soft-404. Regla vigente:
- curso retirado con reemplazo (data/config/redirects.yaml) → 301 al reemplazo;
- lección vieja de un curso vigente → 301 a ese curso;
- lección de un curso retirado con reemplazo → 301 al reemplazo;
- sin equivalente → 410 (con noindex).
"""

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.infrastructure.fastapi.app import app


async def _get(ruta: str, metodo: str = "GET") -> tuple[int, str, str]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.request(metodo, ruta, follow_redirects=False)
    return int(r.status_code), str(r.headers.get("location", "")), str(r.text)


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize(
    ("ruta", "destino"),
    [
        ("/cursos/opencode-intermedio", "/cursos/opencode-profundizacion"),
        ("/cursos/opencode-avanzado", "/cursos/opencode-profundizacion"),
        ("/cursos/opencode-intermedio/leccion-1", "/cursos/opencode-profundizacion"),
        ("/cursos/lenguajes-electronicos-basico/cuestionario-obsoleto", "/cursos/lenguajes-electronicos-basico"),
        ("/cursos/opencode-profundizacion.html", "/cursos/opencode-profundizacion"),
    ],
)
async def test_legacy_con_equivalente_redirige_301(ruta: str, destino: str) -> None:
    status, location, _ = await _get(ruta)
    assert status == 301
    assert location == destino
    status_destino, _, _ = await _get(destino)
    assert status_destino == 200


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize(
    "ruta",
    [
        "/cursos/fastapi-avanzado",
        "/cursos/conversation-ai-rasa/leccion-1",
        "/cursos/curso-obsoleto-2024",
        "/cursos/legacy/modulo-1/seccion-2/quiz",
    ],
)
async def test_legacy_sin_equivalente_responde_410_noindex(ruta: str) -> None:
    status, location, html = await _get(ruta)
    assert status == 410
    assert location == ""
    assert "noindex" in html


@pytest.mark.asyncio  # type: ignore
async def test_legacy_head_de_rastreadores() -> None:
    status, _, _ = await _get("/cursos/ruta-inexistente-bot", metodo="HEAD")
    assert status == 410
    status, location, _ = await _get("/cursos/opencode-avanzado", metodo="HEAD")
    assert (status, location) == (301, "/cursos/opencode-profundizacion")


@pytest.mark.asyncio  # type: ignore
async def test_ninguna_url_vieja_va_a_cursos_en_masa() -> None:
    for ruta in ("/cursos/x", "/cursos/x/y", "/cursos/x/y/z"):
        _, location, _ = await _get(ruta)
        assert location != "/cursos"
