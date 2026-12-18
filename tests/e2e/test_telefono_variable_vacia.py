"""tests/e2e/test_telefono_variable_vacia.py — Una variable pública vacía no deja el sitio sin teléfono (#261)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app
from src.infrastructure.settings import config

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_variables_publicas_vacias_caen_al_valor_por_defecto() -> None:
    nombres = ("WHATSAPP_PHONE", "WHATSAPP_MESSAGE", "BASE_URL", "APP_DATAMAQ_URL")
    codigo = "from src.infrastructure.settings import config as c;" + "".join(f"print(c.{n});" for n in nombres)
    entorno = {**os.environ, **dict.fromkeys(nombres, ""), "PYTHONPATH": str(REPO_ROOT)}

    salida = subprocess.run(
        [sys.executable, "-c", codigo], cwd=REPO_ROOT, env=entorno, capture_output=True, text=True, check=True
    ).stdout.splitlines()

    assert salida[-4] == "541156297160"
    assert all(salida[-4:])


@pytest.mark.asyncio  # type: ignore
async def test_jsonld_nunca_publica_un_mas_suelto(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "WHATSAPP_PHONE", "")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        html = (await ac.get("/")).text

    assert '"telephone"' not in html
