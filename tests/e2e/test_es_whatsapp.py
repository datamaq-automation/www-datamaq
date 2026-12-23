"""tests/e2e/test_es_whatsapp.py — Interruptor ES_WHATSAPP de los botones de contacto (#261)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient, Response

from src.application.content.use_cases.data_service import DataService
from src.domain.chat.entities import LINEAS
from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.generador import generar_sitio_publico
from src.infrastructure.settings import config

JS_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "js"


def _configurar(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, es_whatsapp: bool, widget: bool = True) -> None:
    monkeypatch.setattr(config, "ES_WHATSAPP", es_whatsapp)
    monkeypatch.setattr(config, "CHATWOOT_BASE_URL", "https://chat.example.test" if widget else "")
    monkeypatch.setattr(config, "CHATWOOT_WEBSITE_TOKEN", "token-de-prueba" if widget else "")
    monkeypatch.setattr(config, "CHATWOOT_ENABLED", widget)
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    generar_sitio_publico(public_dir=tmp_path)


async def _pedir(ruta: str) -> Response:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as client:
        return await client.get(ruta)


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize(("es_whatsapp", "widget"), [(True, True), (False, False)])
async def test_sin_modo_chat_efectivo_todo_sigue_en_whatsapp(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, es_whatsapp: bool, widget: bool
) -> None:
    _configurar(monkeypatch, tmp_path, es_whatsapp, widget)
    contacto = (await _pedir("/contact")).text
    assert "c-whatsapp-fab" in contacto
    assert 'data-component="chatwoot-launcher"' not in contacto  # nunca los dos botones (#275)
    assert "contacto whatsapp secundario" not in contacto
    assert "Consultar por chat" not in (await _pedir("/privacidad")).text
    assert "Chat del sitio" not in (await _pedir("/llms.txt")).text


@pytest.mark.asyncio  # type: ignore
async def test_en_modo_chat_cambian_el_boton_flotante_contacto_privacidad_y_llms(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configurar(monkeypatch, tmp_path, False)
    contacto = (await _pedir("/contact")).text
    assert 'data-es-whatsapp="false"' in contacto
    assert 'class="c-whatsapp-fab' not in contacto
    assert 'data-canal="whatsapp"' in contacto
    assert "¿Preferís WhatsApp? Escribinos" in contacto
    assert "sdk.js" not in contacto  # se sigue cargando solo al clic
    assert "«Consultar por chat»" in (await _pedir("/privacidad")).text
    for ruta in ("/llms.txt", "/llms-full.txt"):
        texto = (await _pedir(ruta)).text
        assert "Chat del sitio" in texto
        assert "WhatsApp Directo (Prioritario)" not in texto


@pytest.mark.parametrize(
    ("entorno", "esperado"),
    [({}, True), ({"ES_WHATSAPP": ""}, True), ({"ES_WHATSAPP": "true"}, True), ({"ES_WHATSAPP": "false"}, False)],
)
def test_valores_admitidos_de_es_whatsapp(entorno: dict[str, str], esperado: bool) -> None:
    assert config.leer_es_whatsapp(entorno) is esperado


@pytest.mark.parametrize("valor", ["False", "TRUE", "0", "no", "chat", " false"])
def test_cualquier_otro_valor_impide_arrancar(valor: str) -> None:
    with pytest.raises(RuntimeError, match="ES_WHATSAPP"):
        config.leer_es_whatsapp({"ES_WHATSAPP": valor})


@pytest.mark.parametrize("valor", ["", "whatsapp", "chat"])
def test_cta_canal_definida_impide_arrancar_y_nombra_la_nueva(valor: str) -> None:
    with pytest.raises(RuntimeError, match="ES_WHATSAPP"):
        config.leer_es_whatsapp({"CTA_CANAL": valor, "ES_WHATSAPP": "true"})


@pytest.mark.asyncio  # type: ignore
async def test_en_modo_chat_los_textos_junto_a_los_botones_no_dicen_por_whatsapp(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configurar(monkeypatch, tmp_path, False)
    paginas = [f.read_text(encoding="utf-8") for f in tmp_path.rglob("*.html")]
    canal = DataService(data_dir=str(config.DATA_DIR)).get_canal_contacto()
    for cambio in canal["paginas"]:
        # Si el texto de origen cambia, el reemplazo deja de aplicarse sin avisar.
        assert not any(cambio["buscar"] in html for html in paginas), cambio["buscar"]
        assert any(cambio["reemplazar"] in html for html in paginas), cambio["reemplazar"]
    contacto = (await _pedir("/contact")).text
    assert f'data-texto-error-envio="{canal["texto_error_envio"]}"' in contacto


def test_el_mapa_de_lineas_usa_valores_del_bot() -> None:
    mapa = DataService(data_dir=str(config.DATA_DIR)).get_canal_contacto()["lineas_por_pagina"]
    assert set(mapa.values()) <= {o.valor for o in LINEAS}


_HARNESS = """
const registro = { gtag: [], chat: [], ido: [], medido: 0, prevenidos: [] };
const escuchas = {};
const sesion = {};
let clicEnlace = null;
const boton = {
    dataset: { chatwootBaseUrl: 'https://chat.example.test', chatwootToken: 'tok', esWhatsapp: 'false',
        ctaTexto: 'Consultar por chat', whatsappPhone: '5411', chatLineas: '{"/landing/factor-potencia":"factor_potencia"}' },
    addEventListener: () => {},
};
const enlace = {
    href: 'https://wa.me/5411?text=hola', textContent: 'Ver más',
    addEventListener: (tipo, fn) => { clicEnlace = fn; },
};
let script = null;
globalThis.localStorage = { getItem: () => process.argv[3], setItem: () => {} };
globalThis.sessionStorage = { getItem: (k) => sesion[k] ?? null, setItem: (k, v) => { sesion[k] = v; } };
globalThis.window = {
    localStorage: globalThis.localStorage,
    sessionStorage: globalThis.sessionStorage,
    location: { pathname: '/landing/factor-potencia', search: '', href: 'https://datamaq.com.ar/x',
        assign: (u) => registro.ido.push(u) },
    addEventListener: (tipo, fn) => { escuchas[tipo] = fn; },
    gtag: (...args) => registro.gtag.push(args[1]),
};
globalThis.document = {
    querySelector: (s) => (s === '[data-component="chatwoot-launcher"]' ? boton : null),
    querySelectorAll: () => [enlace],
    createElement: () => (script = { remove() {} }),
    head: { appendChild: () => {} },
};
const clic = () => clicEnlace({ preventDefault: () => registro.prevenidos.push(true) });

const { initChatwootLauncher } = await import('./chat/arranque.js');
initChatwootLauncher(() => { registro.medido += 1; });
clic();
if (process.argv[2] === 'falla') {
    script.onerror();
    clic(); // ya se sabe que no carga: el enlace hace lo suyo
} else {
    window.$chatwoot = {
        setConversationCustomAttributes: (a) => registro.chat.push(a),
        toggle: (v) => registro.chat.push(v),
    };
    escuchas['chatwoot:ready']();
    const confirmacion = { detail: { conversation_id: 9, content_attributes: { datamaq_evento: 'consulta_registrada' } } };
    escuchas['chatwoot:on-message']({ detail: { conversation_id: 9, content_attributes: {} } });
    escuchas['chatwoot:on-message'](confirmacion);
    escuchas['chatwoot:on-message'](confirmacion);
}
console.log(JSON.stringify(registro));
"""


def _ejecutar(tmp_path: Path, caso: str, consentimiento: str = "accepted") -> dict[str, Any]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node no está disponible")
    shutil.copytree(JS_DIR, tmp_path, dirs_exist_ok=True)
    (tmp_path / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    (tmp_path / "harness.js").write_text(_HARNESS, encoding="utf-8")
    proceso = subprocess.run(  # noqa: S603  # binario de node y script propio del test
        [node, "harness.js", caso, consentimiento],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proceso.returncode == 0, proceso.stderr
    return json.loads(proceso.stdout.strip().splitlines()[-1])


def test_el_enlace_abre_el_chat_pasa_la_linea_y_mide_el_registro_una_vez(tmp_path: Path) -> None:
    salida = _ejecutar(tmp_path, "carga")
    atributos = {"pagina_origen": "/landing/factor-potencia", "linea": "factor_potencia"}
    assert salida["chat"] == [atributos, "open"]
    assert salida["gtag"] == ["chat_open", "chat_lead_registrado"]
    assert (salida["ido"], salida["medido"]) == ([], 0)


def test_sin_consentimiento_el_registro_no_se_mide(tmp_path: Path) -> None:
    assert _ejecutar(tmp_path, "carga", "rejected")["gtag"] == []


def test_si_el_chat_no_carga_el_boton_va_a_whatsapp(tmp_path: Path) -> None:
    salida = _ejecutar(tmp_path, "falla")
    assert salida["ido"] == ["https://wa.me/5411?text=hola"]
    assert salida["medido"] == 1
    assert salida["prevenidos"] == [True]
