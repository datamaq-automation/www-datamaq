"""tests/e2e/test_robots_politica_ia.py

Política mixta de crawlers de IA (D21, decisions/2026-11-28_politica-crawlers-ia-mixta.md
del repo padre), servida en robots.txt desde data/config/robots.yaml:
- bots de entrenamiento: sitio comercial sí, /cursos no;
- bots de búsqueda y respuesta, y `*`: acceso completo;
- staging: Disallow: / para todos.
"""

import re
from urllib.robotparser import RobotFileParser

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore
from pydantic import ValidationError

from src.application.seo.dtos.seo_dto import RobotsModel
from src.infrastructure.fastapi.app import app
from src.infrastructure.settings.config import config

ENTRENAMIENTO = [
    "GPTBot",
    "ClaudeBot",
    "anthropic-ai",
    "Google-Extended",
    "CCBot",
    "Applebot-Extended",
    "Meta-ExternalAgent",
    # Crawler de entrenamiento de Cohere: D21 aplicado por el padre (misma categoría).
    "cohere-ai",
]
BUSQUEDA = ["OAI-SearchBot", "ChatGPT-User", "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User"]
GENERALES = ["*", "Googlebot", "Bingbot"]
COMERCIAL = ["/", "/guias", "/guias/factor-potencia-normativa-edenor-edesur", "/landing/calidad-energia", "/casos"]
CURSOS = ["/cursos", "/cursos/entende-tu-factura-energia", "/cursos/entende-tu-factura-energia/leccion-1"]
BASE = "https://datamaq.com.ar"


async def _robots_txt() -> str:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as ac:
        r = await ac.get("/robots.txt")
    assert r.status_code == 200
    assert str(r.headers["content-type"]).startswith("text/plain")
    return str(r.text)


async def _parser() -> RobotFileParser:
    parser = RobotFileParser()
    parser.parse((await _robots_txt()).splitlines())
    return parser


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("bot", ENTRENAMIENTO)
async def test_entrenamiento_sin_cursos_con_sitio_comercial(bot: str) -> None:
    parser = await _parser()
    for ruta in CURSOS:
        assert not parser.can_fetch(bot, f"{BASE}{ruta}"), f"{bot} puede leer {ruta}"
    for ruta in COMERCIAL:
        assert parser.can_fetch(bot, f"{BASE}{ruta}"), f"{bot} no puede leer {ruta}"


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("bot", BUSQUEDA + GENERALES)
async def test_busqueda_y_generales_con_acceso_completo(bot: str) -> None:
    parser = await _parser()
    for ruta in CURSOS + COMERCIAL:
        assert parser.can_fetch(bot, f"{BASE}{ruta}"), f"{bot} no puede leer {ruta}"


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("bot", ENTRENAMIENTO + BUSQUEDA + GENERALES)
async def test_api_y_dev_excluidas_para_todos(bot: str) -> None:
    parser = await _parser()
    assert not parser.can_fetch(bot, f"{BASE}/api/v1/contact")
    assert not parser.can_fetch(bot, f"{BASE}/dev/preview/hero")


@pytest.mark.asyncio  # type: ignore
async def test_un_solo_grupo_por_user_agent_y_sitemap() -> None:
    texto = await _robots_txt()
    agentes = [a.lower() for a in re.findall(r"^User-agent:\s*(\S+)", texto, re.M)]
    assert len(agentes) == len(set(agentes))
    assert set(agentes) >= {a.lower() for a in ENTRENAMIENTO + BUSQUEDA + ["*"]}
    # Grupos separados por una línea en blanco, y el Sitemap al final.
    assert texto.count("\n\nUser-agent:") + texto.count("\n\n# ") >= 2
    assert texto.rstrip().endswith(f"Sitemap: {config.BASE_URL.rstrip('/')}/sitemap.xml")


def test_modelo_rechaza_user_agent_duplicado() -> None:
    with pytest.raises(ValidationError):
        RobotsModel.model_validate(
            {
                "grupos": [
                    {"nombre": "a", "user_agents": ["GPTBot"]},
                    {"nombre": "b", "user_agents": ["gptbot"]},
                ]
            }
        )


@pytest.mark.asyncio  # type: ignore
async def test_staging_bloquea_todo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "NOINDEX_ALL", True)
    texto = await _robots_txt()
    parser = RobotFileParser()
    parser.parse(texto.splitlines())
    for bot in ENTRENAMIENTO + BUSQUEDA + GENERALES:
        assert not parser.can_fetch(bot, f"{BASE}/")
