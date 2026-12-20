"""tests/unit/test_atribucion_privacidad.py — Privacidad de atribución D48 (issue #115).

Verifica el contrato en Node.js sobre los módulos reales AttributionTracker.js y CookieManager.js:
- Sin consentimiento (`userConsent !== 'accepted'`): prohibido escribir en localStorage;
  la atribución se mantiene solo en sessionStorage para la sesión actual (gclid, gbraid, wbraid, UTMs).
- Con consentimiento (`userConsent === 'accepted'`): se persiste en localStorage (30 días)
  y se recupera en una sesión nueva (sessionStorage vacío).
- Al revocar o rechazar consentimiento en CookieManager.js: se limpia también la clave
  de atribución de localStorage (`dm_attribution_v1`).
"""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ATTR_JS = REPO_ROOT / "static/js/modules/AttributionTracker.js"
COOKIE_JS = REPO_ROOT / "static/js/modules/CookieManager.js"


def _run_attribution(
    *,
    search: str,
    consent: str | None = None,
    initial_local: dict[str, str] | None = None,
    initial_session: dict[str, str] | None = None,
    referrer: str = "",
) -> dict[str, Any]:
    local_init: dict[str, str] = dict(initial_local or {})
    if consent is not None:
        local_init["userConsent"] = consent
    session_init: dict[str, str] = dict(initial_session or {})

    script = (
        "import fs from 'node:fs';\n"
        f"const localStore = {json.dumps(local_init)};\n"
        f"const sessionStore = {json.dumps(session_init)};\n"
        "const localWrites = [];\n"
        "const sessionWrites = [];\n"
        "globalThis.localStorage = {\n"
        "  getItem: (k) => (k in localStore ? localStore[k] : null),\n"
        "  setItem: (k, v) => { localWrites.push(k); localStore[k] = String(v); },\n"
        "  removeItem: (k) => { delete localStore[k]; },\n"
        "};\n"
        "globalThis.sessionStorage = {\n"
        "  getItem: (k) => (k in sessionStore ? sessionStore[k] : null),\n"
        "  setItem: (k, v) => { sessionWrites.push(k); sessionStore[k] = String(v); },\n"
        "  removeItem: (k) => { delete sessionStore[k]; },\n"
        "};\n"
        f"globalThis.window = {{ location: {{ search: {json.dumps(search)}, pathname: '/landing/bancos-capacitores', hostname: 'datamaq.com.ar' }} }};\n"
        f"globalThis.document = {{ referrer: {json.dumps(referrer)} }};\n"
        f"const code = fs.readFileSync({json.dumps(str(ATTR_JS))}, 'utf8');\n"
        "const mod = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'));\n"
        "const source = mod.getAttributionSource();\n"
        "const record = mod.getAttributionRecord();\n"
        "process.stdout.write(JSON.stringify({ source, record, localStore, sessionStore, localWrites, sessionWrites }));\n"
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    resultado: dict[str, Any] = json.loads(res.stdout)
    return resultado


@pytest.mark.parametrize(  # type: ignore
    ("consent", "search"),
    [
        (None, "?gclid=TEST_GCLID_123&utm_campaign=reactiva"),
        ("rejected", "?gbraid=TEST_GBRAID_456&utm_source=google_ads&utm_medium=cpc"),
        (None, "?wbraid=TEST_WBRAID_789"),
    ],
)
def test_sin_consentimiento_no_escribe_localstorage_pero_mantiene_sesion(consent: str | None, search: str) -> None:
    res = _run_attribution(search=search, consent=consent)

    assert "Google Ads (SEM)" in res["source"]
    assert res["localWrites"] == []
    assert "dm_attribution_v1" not in res["localStore"]
    assert res["record"] is None
    assert res["sessionStore"].get("dm_traffic_source") == res["source"]

    # Navegación posterior en la misma sesión (URL sin parámetros): conserva atribución desde sessionStorage
    res_siguiente = _run_attribution(
        search="",
        consent=consent,
        initial_local=res["localStore"],
        initial_session=res["sessionStore"],
    )
    assert res_siguiente["source"] == res["source"]
    assert res_siguiente["localWrites"] == []
    assert "dm_attribution_v1" not in res_siguiente["localStore"]


def test_con_consentimiento_persiste_en_localstorage_y_recupera_en_nueva_sesion() -> None:
    res = _run_attribution(
        search="?gclid=CONSENT_GCLID_999&utm_source=google_ads&utm_medium=cpc&utm_campaign=pilar_t3",
        consent="accepted",
    )

    assert "Google Ads (SEM)" in res["source"]
    assert "pilar_t3" in res["source"]
    assert "dm_attribution_v1" in res["localWrites"]
    assert "dm_attribution_v1" in res["localStore"]
    assert res["record"] is not None
    assert res["record"]["gclid"] == "CONSENT_GCLID_999"
    assert res["record"]["utmCampaign"] == "pilar_t3"

    # Nueva sesión (sessionStorage vacío, URL limpia): recupera desde localStorage
    res_nueva_sesion = _run_attribution(
        search="",
        consent="accepted",
        initial_local=res["localStore"],
        initial_session={},
    )
    assert res_nueva_sesion["source"] == res["source"]
    assert res_nueva_sesion["sessionStore"].get("dm_traffic_source") == res["source"]


def test_revocar_y_rechazar_consentimiento_limpian_atribucion_en_localstorage() -> None:
    script = (
        "import fs from 'node:fs';\n"
        "const store = { userConsent: 'accepted', dm_attribution_v1: JSON.stringify({ source: 'Google Ads', timestamp: Date.now() }) };\n"
        "let reloads = 0;\n"
        "globalThis.localStorage = {\n"
        "  getItem: (k) => (k in store ? store[k] : null),\n"
        "  setItem: (k, v) => { store[k] = String(v); },\n"
        "  removeItem: (k) => { delete store[k]; },\n"
        "};\n"
        "globalThis.window = { location: { reload: () => { reloads += 1; } } };\n"
        "const clases = () => { const s = new Set(); return { add: (c) => s.add(c), remove: (c) => s.delete(c), has: (c) => s.has(c) }; };\n"
        "globalThis.document = { body: { classList: clases() } };\n"
        f"const attrCode = fs.readFileSync({json.dumps(str(ATTR_JS))}, 'utf8');\n"
        "const attrDataUrl = 'data:text/javascript;base64,' + Buffer.from(attrCode).toString('base64');\n"
        f"const rawCookie = fs.readFileSync({json.dumps(str(COOKIE_JS))}, 'utf8')\n"
        "  .replace(\"import { error as logError } from '../compartido/logger.js';\", 'const logError = () => {};')\n"
        "  .replace('./AttributionTracker.js', attrDataUrl);\n"
        "const cookieMod = await import('data:text/javascript;base64,' + Buffer.from(rawCookie).toString('base64'));\n"
        "cookieMod.revokeConsent();\n"
        "const trasRevocar = { ...store };\n"
        "store.dm_attribution_v1 = JSON.stringify({ source: 'Google Ads', timestamp: Date.now() });\n"
        "const boton = () => { const h = []; return { addEventListener: (_e, f) => h.push(f), click: () => h.forEach((f) => f()) }; };\n"
        "const banner = { classList: clases() }; const aceptar = boton(); const rechazar = boton();\n"
        "cookieMod.initCookieManager(banner, aceptar, rechazar, () => {});\n"
        "rechazar.click();\n"
        "const trasRechazar = { ...store };\n"
        "process.stdout.write(JSON.stringify({ reloads, trasRevocar, trasRechazar }));\n"
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    datos: dict[str, Any] = json.loads(res.stdout)

    assert datos["reloads"] == 1
    assert "userConsent" not in datos["trasRevocar"]
    assert "dm_attribution_v1" not in datos["trasRevocar"]
    assert datos["trasRechazar"].get("userConsent") == "rejected"
    assert "dm_attribution_v1" not in datos["trasRechazar"]
