"""tests/e2e/test_cursos_query_noindex.py

Las variantes de /cursos con query (búsquedas internas viejas como ?c_search=…, que
Bing rastrea) llevan canonical a /cursos y `noindex, follow`. Los parámetros de
seguimiento (utm_*, gclid…) no cambian la indexación.
"""

import re

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.urls_seo import query_no_canonica

BASE = "https://datamaq.com.ar"


async def _meta(ruta: str) -> tuple[str, str]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as ac:
        html = str((await ac.get(ruta)).text)
    canonical = re.search(r"rel='canonical' href='([^']*)'", html)
    robots = re.search(r"<meta name=['\"]robots['\"] content=['\"]([^'\"]*)['\"]", html)
    assert canonical is not None and robots is not None
    return canonical.group(1), robots.group(1)


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("ruta", ["/cursos?c_search=plc", "/cursos?c_search=", "/cursos?pagina=2&orden=az"])
async def test_query_no_canonica_noindex_follow(ruta: str) -> None:
    canonical, robots = await _meta(ruta)
    assert canonical == f"{BASE}/cursos"
    assert robots.replace(" ", "") == "noindex,follow"


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("ruta", ["/cursos", "/cursos?utm_source=google&utm_medium=cpc", "/cursos?gclid=abc"])
async def test_sin_query_o_con_seguimiento_sigue_indexable(ruta: str) -> None:
    canonical, robots = await _meta(ruta)
    assert canonical == f"{BASE}/cursos"
    assert robots.replace(" ", "") == "index,follow"


@pytest.mark.asyncio  # type: ignore
async def test_view_all_mantiene_noindex_nofollow() -> None:
    _, robots = await _meta("/cursos?view=all")
    assert robots.replace(" ", "") == "noindex,nofollow"


def test_query_no_canonica() -> None:
    assert query_no_canonica({"c_search": "x"})
    assert query_no_canonica({"utm_source": "a", "c_search": "x"})
    assert not query_no_canonica({})
    assert not query_no_canonica({"utm_source": "a", "gclid": "b", "fbclid": "c", "_gl": "d"})
