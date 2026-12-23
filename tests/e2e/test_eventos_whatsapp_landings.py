"""tests/e2e/test_eventos_whatsapp_landings.py — Eventos propios de los enlaces a WhatsApp de las landings (#270).

Antes eran `onclick` en las plantillas: nombre y etiqueta tienen que seguir siendo los mismos.
"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

JS_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "js"
B2B = "contact_whatsapp_b2b"
PLANOS = "conversion_whatsapp_planos"
ESPERADOS: dict[str, list[tuple[str, str]]] = {
    "calidad-energia": [(B2B, f"whatsapp_calidad_energia{s}") for s in ("", "_form", "_visita", "_inline")],
    "eficiencia-energetica": [(B2B, f"whatsapp_eficiencia_energetica{s}") for s in ("", "_inline")],
    "montaje-electromecanico-bt": [
        (B2B, f"whatsapp_{s}") for s in ("obras_montaje", "obras_montaje_form", "obras_visita", "obras_inline")
    ],
    "planos-electricos": [(PLANOS, "whatsapp_planos"), (PLANOS, "whatsapp_planos_form")],
    "adquisicion-datos-produccion": [(B2B, "whatsapp_adquisicion_datos_produccion")],
    "telemetria-industrial": [(B2B, "whatsapp_telemetria_industrial")],
}


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("landing", sorted(ESPERADOS))
async def test_cada_enlace_declara_su_evento(landing: str) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as cliente:
        html = (await cliente.get(f"/landing/{landing}")).text

    enlaces = [a for a in re.findall(r"<a\b[^>]*>", html, flags=re.S) if "data-evento=" in a]
    hallados: list[tuple[str, str]] = []
    for enlace in enlaces:
        assert 'href="https://wa.me/' in enlace  # solo así los toma la medición de WhatsApp
        par = re.search(r'data-evento="([^"]+)" data-evento-etiqueta="([^"]+)"', enlace)
        assert par is not None
        hallados.append((par[1], par[2]))
    assert sorted(hallados) == sorted(ESPERADOS[landing])


_HARNESS = """
const registro = [];
globalThis.localStorage = { getItem: () => null, setItem: () => {} };
globalThis.sessionStorage = { getItem: () => null, setItem: () => {} };
globalThis.document = { addEventListener: () => {}, referrer: '', querySelector: () => null };
globalThis.window = {
    location: { pathname: '/landing/x', search: '', href: 'https://datamaq.com.ar/landing/x', hostname: 'datamaq.com.ar' },
    localStorage: globalThis.localStorage,
    addEventListener: () => {},
    gtag: (...args) => registro.push([args[1], args[2].event_label]),
};
Object.defineProperty(globalThis, 'navigator', { value: { sendBeacon: () => true }, configurable: true });
const atributos = { 'data-evento': 'contact_whatsapp_b2b', 'data-evento-etiqueta': 'whatsapp_prueba', 'data-cta': 'inline' };
const enlace = { getAttribute: (n) => atributos[n] ?? null, classList: { contains: () => false }, closest: () => null };
const { medirClicWhatsApp } = await import('./app.js');
medirClicWhatsApp(enlace);
console.log(JSON.stringify(registro));
"""


def test_el_clic_emite_primero_el_evento_propio_y_despues_whatsapp_click(tmp_path: Path) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node no está disponible")
    shutil.copytree(JS_DIR, tmp_path, dirs_exist_ok=True)
    (tmp_path / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    (tmp_path / "harness.js").write_text(_HARNESS, encoding="utf-8")

    proceso = subprocess.run(  # noqa: S603  # binario de node y script propio del test
        [node, "harness.js"], cwd=tmp_path, capture_output=True, text=True, timeout=30, check=False
    )

    assert proceso.returncode == 0, proceso.stderr
    registro = json.loads(proceso.stdout.strip().splitlines()[-1])
    assert registro == [["contact_whatsapp_b2b", "whatsapp_prueba"], ["whatsapp_click", "Inline"]]
