"""tests/e2e/test_eventos_lead_landing.py — Evento propio de lead de las landings (issue #116).

Las plantillas disparaban `generate_lead_industrial` desde `onsubmit`, que nunca se ejecutaba:
FormManager deshabilita el botón al enviar y el navegador cancela el envío nativo. Ahora lo
emite FormManager, solo con respuesta correcta, junto al `generate_lead` de siempre.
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

# (ruta, evento, etiqueta)
LANDINGS = [
    ("/landing/calidad-energia", "generate_lead_industrial", "form_calidad_energia"),
    ("/landing/eficiencia-energetica", "generate_lead_industrial", "form_eficiencia_energetica"),
    ("/landing/montaje-electromecanico-bt", "generate_lead_industrial", "form_obras_montaje"),
    ("/landing/planos-electricos", "generate_lead_industrial", "form_planos"),
    ("/landing/telemetria-industrial", "generate_lead_industrial", "form_telemetria_industrial"),
    ("/landing/adquisicion-datos-produccion", "generate_lead_industrial", "form_adquisicion_datos_produccion"),
    (
        "/landing/electronica-industrial-grafica-papelera",
        "generate_lead_industrial",
        "form_electronica_industrial_grafica_papelera",
    ),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(("ruta", "evento", "etiqueta"), LANDINGS)
async def test_formulario_declara_su_evento_sin_onsubmit(ruta: str, evento: str, etiqueta: str) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as client:
        html = (await client.get(ruta)).text
    formularios = re.findall(r"<form\b[^>]*>", html)
    assert len(formularios) == 1
    assert f'data-lead-event="{evento}"' in formularios[0]
    assert f'data-lead-event-label="{etiqueta}"' in formularios[0]
    assert "onsubmit" not in formularios[0]


def _enviar(dataset: dict[str, str], ok: bool) -> list[list[str]]:
    """Ejecuta FormManager.submitForm en Node y devuelve los eventos gtag emitidos como [nombre, etiqueta]."""
    script = (
        "import fs from 'node:fs';\n"
        f"const code = fs.readFileSync({json.dumps(str(FORM_JS))}, 'utf8').replace(/^import .*$/gm, '');\n"
        "const stubs = 'const getAttributionSource = () => \"\"; const captureAndPersistCampaign = () => null;'\n"
        "  + 'const logError = () => {}; const logInfo = () => {};';\n"
        "const m = await import('data:text/javascript;base64,' + Buffer.from(stubs + code).toString('base64'));\n"
        "const eventos = [];\n"
        "globalThis.window = { gtag: (c, n, p) => { if (c === 'event') eventos.push([n, p.event_label || '']); } };\n"
        f"globalThis.fetch = async () => ({{ ok: {json.dumps(ok)}, status: {201 if ok else 500} }});\n"
        "const yo = { form: { innerHTML: '', querySelector: () => null,"
        f" dataset: {json.dumps(dataset)} }}, collectData: () => ({{}}), apiUrl: '/x',"
        " nextBtn: null, prevBtn: null, finalCtaText: '' };\n"
        "globalThis.document = { createElement: () => ({}) };\n"
        "await m.FormManager.prototype.submitForm.call(yo);\n"
        "process.stdout.write(JSON.stringify(eventos));\n"
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    eventos: list[list[str]] = json.loads(res.stdout)
    return eventos


DATOS_LANDING = {"leadEvent": "generate_lead_industrial", "leadEventLabel": "form_calidad_energia"}


def test_envio_correcto_emite_generate_lead_y_el_evento_de_la_landing() -> None:
    assert _enviar(DATOS_LANDING, ok=True) == [
        ["generate_lead", ""],
        ["generate_lead_industrial", "form_calidad_energia"],
    ]


def test_formulario_general_emite_solo_generate_lead() -> None:
    assert _enviar({}, ok=True) == [["generate_lead", ""]]


def test_envio_fallido_no_emite_eventos() -> None:
    assert _enviar(DATOS_LANDING, ok=False) == []
