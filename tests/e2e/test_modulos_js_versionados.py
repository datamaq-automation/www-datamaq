"""tests/e2e/test_modulos_js_versionados.py — Los módulos que importa cada script llevan versión por contenido (#261)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib
import json
import re
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

RAIZ = Path(__file__).resolve().parent.parent.parent
JS = RAIZ / "static" / "js"
ENTRADAS = {"app.js", "cursos/arranque.js", "preview-telemetry.js"}
_IMPORT = re.compile(r"""^(?:import|export)\b[^'"]*?from\s+['"](\.[^'"]+)['"]|^import\s+['"](\.[^'"]+)['"]""", re.M)


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("ruta", ["/", "/contact", "/landing/factor-potencia", "/guias", "/privacidad"])
async def test_el_mapa_va_antes_de_los_modulos_y_usa_el_hash_de_cada_archivo(ruta: str) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as cliente:
        html = (await cliente.get(ruta)).text
    mapa = re.search(r'<script type="importmap">(.*?)</script>', html, re.S)
    assert mapa is not None
    assert mapa.start() < html.index('<script type="module"')
    imports: dict[str, str] = json.loads(mapa[1])["imports"]
    modulos = [a for a in JS.rglob("*.js") if a.relative_to(JS).as_posix() not in ENTRADAS]
    assert len(imports) == len(modulos)
    for archivo in modulos:
        url = "/" + archivo.relative_to(RAIZ).as_posix()
        assert imports[url] == f"{url}?v={hashlib.sha256(archivo.read_bytes()).hexdigest()[:12]}"


def test_todo_lo_que_se_importa_esta_en_el_mapa() -> None:
    """El mapa cubre `static/js`: un import que salga de ahí quedaría sin versión."""
    for archivo in JS.rglob("*.js"):
        for partes in _IMPORT.findall(archivo.read_text(encoding="utf-8")):
            destino = (archivo.parent / (partes[0] or partes[1])).resolve()
            assert destino.is_file() and destino.is_relative_to(JS), f"{archivo.name}: {partes}"
            assert destino.relative_to(JS).as_posix() not in ENTRADAS, f"{archivo.name}: importa una entrada"
