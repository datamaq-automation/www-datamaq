"""tests/e2e/test_consent_mode_v2.py — Consent Mode v2 (issue #116), ejecutando los módulos en Node.js.

El sitio usa el modo básico: no se carga ningún tag hasta que el usuario acepta.
Contrato que se verifica:
- Al aceptar: `consent default` con las 4 señales en `denied`, ANTES del `update` a
  `granted`, y los dos antes de insertar gtag.js y de cualquier `js`/`config`.
- En staging (www-dev) y en local no se carga nada ni se escribe en dataLayer.
- Banner: sin decisión, se muestra y no carga; rechazar no carga; aceptar carga una sola
  vez; un consentimiento previo carga al iniciar.
"""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from tests.sitemap_datos import rutas_del_sitemap

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TP_JS = REPO_ROOT / "static/js/modules/ThirdPartyScriptsManager.js"
COOKIE_JS = REPO_ROOT / "static/js/modules/CookieManager.js"
SENALES = ("ad_storage", "analytics_storage", "ad_user_data", "ad_personalization")

_STUBS = """
globalThis.window = globalThis;
globalThis.location = { hostname: HOSTNAME };
globalThis.APP_CONFIG = APP;
globalThis.addEventListener = () => {};
globalThis.dispatchEvent = () => {};
globalThis.sessionStorage = { getItem: () => null, setItem: () => {} };
const eventos = [];
globalThis.document = {
  createElement: (tag) => ({ tag }),
  head: { appendChild: (el) => eventos.push(['script', el.src]) },
  getElementsByTagName: () => [{ parentNode: { insertBefore: (el) => eventos.push(['script', el.src]) } }],
};
"""


# Mismo comando que el inline de templates/sitio/partials/scripts.html, empujado como `arguments`.
_INLINE_DEFAULT = (
    "(function () { globalThis.dataLayer.push(arguments); })('consent', 'default', "
    "{ ad_storage: 'denied', analytics_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied' });\n"
)


def _importar(ruta: Path, import_logger: str, stub_logger: str) -> str:
    return (
        f"const code = fs.readFileSync({json.dumps(str(ruta))}, 'utf8').replace({json.dumps(import_logger)},"
        f" {json.dumps(stub_logger)});\n"
        "const m = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'));\n"
    )


def _cargar_scripts(
    app_config: dict[str, Any],
    hostname: str = "datamaq.com.ar",
    inline_default: bool = False,
    cargas: int = 1,
) -> list[Any]:
    """Ejecuta loadThirdPartyScripts `cargas` veces y devuelve dataLayer y scripts en orden.

    Con `inline_default`, antes de cargar se replica el inline de partials/scripts.html
    (`gtag('consent', 'default', …)` con objeto `arguments`, como en el navegador).
    """
    script = (
        "import fs from 'node:fs';\n"
        f"const HOSTNAME = {json.dumps(hostname)}; const APP = {json.dumps(app_config)};\n"
        + _STUBS
        + _importar(
            TP_JS,
            "import { debug, warn } from '../compartido/logger.js';",
            "const debug = () => {}; const warn = () => {};",
        )
        + "m.loadThirdPartyScripts();\n"
        "const capa = (globalThis.dataLayer || []).map((a) => ['dl', ...Array.from(a)]);\n"
        "process.stdout.write(JSON.stringify({ eventos, capa, orden: globalThis.__orden || null }));\n"
    )
    # Orden global: interceptamos dataLayer.push y appendChild en una sola secuencia.
    script = script.replace(
        "m.loadThirdPartyScripts();",
        "globalThis.__orden = [];\n"
        "globalThis.dataLayer = []; const push0 = globalThis.dataLayer.push.bind(globalThis.dataLayer);\n"
        "globalThis.dataLayer.push = (a) => { globalThis.__orden.push(['dl', ...Array.from(a)]); return push0(a); };\n"
        "const app0 = document.head.appendChild;\n"
        "document.head.appendChild = (el) => { globalThis.__orden.push(['script', el.src]); return app0(el); };\n"
        + (_INLINE_DEFAULT if inline_default else "")
        + "m.loadThirdPartyScripts();\n" * cargas,
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    datos: dict[str, Any] = json.loads(res.stdout)
    return list(datos["orden"])


_APP_PROD: dict[str, Any] = {"gaId": "G-TEST123", "googleAdsId": "AW-123", "clarityId": "", "isStaging": False}


def test_consent_default_denied_antes_del_update_y_de_gtag() -> None:
    orden = _cargar_scripts(_APP_PROD)
    comandos = [(e[1], e[2]) if e[0] == "dl" and len(e) > 2 else (e[0], e[1]) for e in orden]

    i_default = comandos.index(("consent", "default"))
    i_update = comandos.index(("consent", "update"))
    i_script = next(i for i, e in enumerate(orden) if e[0] == "script" and "googletagmanager.com/gtag/js" in e[1])
    i_config = next(i for i, e in enumerate(orden) if e[0] == "dl" and e[1] == "config")

    assert i_default == 0, f"consent default tiene que ser el primer comando: {orden}"
    assert i_default < i_update < i_script < i_config

    default = orden[i_default][3]
    update = orden[i_update][3]
    assert all(default[s] == "denied" for s in SENALES), default
    assert all(update[s] == "granted" for s in SENALES), update


def _consents(orden: list[Any]) -> list[str]:
    return [e[2] for e in orden if e[0] == "dl" and len(e) > 2 and e[1] == "consent"]


def test_con_default_inline_no_se_repite_el_default() -> None:
    """Issue #261: el inline ya fijó el default; el módulo no emite otro (default tardío)."""
    orden = _cargar_scripts(_APP_PROD, inline_default=True)
    assert _consents(orden) == ["default", "update"], orden


@pytest.mark.parametrize("inline_default", [True, False])  # type: ignore
def test_nunca_hay_consent_default_despues_de_un_update(inline_default: bool) -> None:
    """Issue #261: aunque la carga corra dos veces, ningún `default` sigue a un `update`."""
    consents = _consents(_cargar_scripts(_APP_PROD, inline_default=inline_default, cargas=2))
    assert consents.count("default") == 1, consents
    assert consents[0] == "default", consents


def test_sin_ga_id_carga_gtag_con_el_id_de_ads() -> None:
    """Issue #261: con gaId vacío, gtag.js se carga con el ID de Ads y solo se configura Ads.

    La etiqueta de Google de Ads incluye el destino GA4 (verificado en el gtag.js servido),
    así que page_view y los eventos siguen llegando a GA4 sin `config` de un G-.
    """
    orden = _cargar_scripts({**_APP_PROD, "gaId": ""})
    scripts = [e[1] for e in orden if e[0] == "script"]
    configs = [e[2] for e in orden if e[0] == "dl" and e[1] == "config"]
    assert scripts == ["https://www.googletagmanager.com/gtag/js?id=AW-123"]
    assert configs == ["AW-123"]


@pytest.mark.parametrize(  # type: ignore
    ("app_config", "hostname"),
    [
        ({**_APP_PROD, "isStaging": True}, "www-dev.datamaq.com.ar"),
        (_APP_PROD, "localhost"),
        (_APP_PROD, "127.0.0.1"),
    ],
)
def test_staging_y_local_no_cargan_analitica(app_config: dict[str, Any], hostname: str) -> None:
    assert _cargar_scripts(app_config, hostname) == []


def _banner(consentimiento_previo: str | None, accion: str | None) -> dict[str, Any]:
    script = (
        "import fs from 'node:fs';\n"
        f"const previo = {json.dumps(consentimiento_previo)}; const accion = {json.dumps(accion)};\n"
        "const almacen = previo === null ? {} : { userConsent: previo };\n"
        "globalThis.localStorage = { getItem: (k) => (k in almacen ? almacen[k] : null),"
        " setItem: (k, v) => { almacen[k] = String(v); }, removeItem: (k) => { delete almacen[k]; } };\n"
        "const clases = () => { const s = new Set(); return { add: (c) => s.add(c), remove: (c) => s.delete(c),"
        " has: (c) => s.has(c) }; };\n"
        "globalThis.document = { body: { classList: clases() } };\n"
        "const boton = () => { const h = []; return { addEventListener: (_e, f) => h.push(f), click: () => h.forEach((f) => f()) }; };\n"
        "const banner = { classList: clases() }; const aceptar = boton(); const rechazar = boton();\n"
        "let cargas = 0;\n"
        + _importar(
            COOKIE_JS,
            "import { error as logError } from '../compartido/logger.js';\n"
            "import { clearPersistentAttribution } from '../atribucion/arranque.js';",
            "const logError = () => {};\n"
            "const clearPersistentAttribution = () => { localStorage.removeItem('dm_attribution_v1'); };",
        )
        + "m.initCookieManager(banner, aceptar, rechazar, () => { cargas += 1; });\n"
        "const visibleAlIniciar = banner.classList.has('is-visible');\n"
        "if (accion === 'aceptar') aceptar.click();\n"
        "if (accion === 'rechazar') rechazar.click();\n"
        "process.stdout.write(JSON.stringify({ cargas, visibleAlIniciar,"
        " visibleAlFinal: banner.classList.has('is-visible'), guardado: almacen.userConsent ?? null }));\n"
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    resultado: dict[str, Any] = json.loads(res.stdout)
    return resultado


def test_sin_decision_muestra_el_banner_y_no_carga() -> None:
    r = _banner(None, None)
    assert r == {"cargas": 0, "visibleAlIniciar": True, "visibleAlFinal": True, "guardado": None}


def test_rechazar_no_carga() -> None:
    r = _banner(None, "rechazar")
    assert r["cargas"] == 0 and r["guardado"] == "rejected" and not r["visibleAlFinal"]


def test_aceptar_carga_una_vez() -> None:
    r = _banner(None, "aceptar")
    assert r["cargas"] == 1 and r["guardado"] == "accepted" and not r["visibleAlFinal"]


def test_consentimiento_previo() -> None:
    assert _banner("accepted", None)["cargas"] == 1
    assert _banner("rejected", None) == {
        "cargas": 0,
        "visibleAlIniciar": False,
        "visibleAlFinal": False,
        "guardado": "rejected",
    }


@pytest.mark.asyncio  # type: ignore
async def test_default_denied_inline_antes_de_app_js_en_todas_las_paginas() -> None:
    """Garantía principal de orden: el inline de partials/scripts.html fija el default antes de app.js."""
    import re

    from httpx import ASGITransport, AsyncClient

    from src.infrastructure.fastapi.app import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        locs: list[str] = re.findall(r"<loc>https://datamaq\.com\.ar(.*?)</loc>", (await ac.get("/sitemap.xml")).text)
        assert len(locs) == len(rutas_del_sitemap())
        for ruta in locs:
            html = (await ac.get(ruta or "/")).text
            i_default = html.find("gtag('consent', 'default'")
            i_app = html.find("/static/js/app.js")
            assert i_default != -1, f"{ruta}: sin consent default inline"
            assert i_default < i_app, f"{ruta}: el default va después de app.js"
            bloque = html[i_default : html.find("});", i_default)]
            assert all(f"'{s}': 'denied'" in bloque for s in SENALES), f"{ruta}: {bloque}"
            assert "googletagmanager.com/gtag/js" not in html, f"{ruta}: gtag.js en el HTML inicial"
