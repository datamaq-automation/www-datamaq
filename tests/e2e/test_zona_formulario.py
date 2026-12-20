"""tests/e2e/test_zona_formulario.py — La zona elegida en el formulario no la pisa data-localidad.

En la landing de planos la persona elige la ubicación de la planta, pero FormManager daba
prioridad al `data-localidad` fijo de la plantilla y el lead quedaba como "Zona Norte GBA".
"""

import json
import re
import subprocess
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
FORM_JS = REPO_ROOT / "static/js/modules/FormManager.js"


def _zona_enviada(dataset: dict[str, str], campos: dict[str, dict[str, str]]) -> str | None:
    """Ejecuta FormManager.collectData en Node; `campos` mapea selector → {type, value}."""
    script = (
        "import fs from 'node:fs';\n"
        f"const code = fs.readFileSync({json.dumps(str(FORM_JS))}, 'utf8').replace(/^import .*$/gm, '');\n"
        "const stubs = 'const getAttributionSource = () => \"\"; const captureAndPersistCampaign = () => null;'\n"
        "  + 'const logError = () => {}; const logInfo = () => {};';\n"
        "const m = await import('data:text/javascript;base64,' + Buffer.from(stubs + code).toString('base64'));\n"
        f"const campos = {json.dumps(campos)};\n"
        "globalThis.window = { location: { href: 'https://datamaq.com.ar/' } };\n"
        "globalThis.document = { querySelector: () => null };\n"
        "globalThis.HTMLInputElement = class {}; globalThis.HTMLTextAreaElement = class {};\n"
        f"const yo = {{ form: {{ dataset: {json.dumps(dataset)}, querySelector: (s) => campos[s] || null }},"
        " submissionKey: 'k' };\n"
        "const datos = m.FormManager.prototype.collectData.call(yo);\n"
        "process.stdout.write(JSON.stringify(datos.geographicLocation));\n"
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    zona: str | None = json.loads(res.stdout)
    return zona


FIJA = {"localidad": "Zona Norte GBA"}


@pytest.mark.parametrize("elegida", ["CABA", "GBA Oeste / Sur", "Otra ubicación"])  # type: ignore
def test_la_zona_del_selector_pesa_mas_que_data_localidad(elegida: str) -> None:
    campos = {'[name="ubicacion"]': {"type": "select-one", "value": elegida}}
    assert _zona_enviada(FIJA, campos) == elegida


def test_input_oculto_no_cuenta_como_eleccion() -> None:
    campos = {'[name="ubicacion"]': {"type": "hidden", "value": "valor oculto"}}
    assert _zona_enviada(FIJA, campos) == "Zona Norte GBA"
    assert _zona_enviada({}, campos) == "valor oculto"


def test_sin_campo_se_usa_el_valor_de_la_plantilla() -> None:
    assert _zona_enviada(FIJA, {}) == "Zona Norte GBA"
    assert _zona_enviada({}, {}) is None


@pytest.mark.asyncio  # type: ignore
async def test_la_landing_de_planos_ofrece_el_selector() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as client:
        html = (await client.get("/landing/planos-electricos")).text
    assert re.search(r'<select[^>]*name="ubicacion"', html)
