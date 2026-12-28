"""tests/e2e/test_chatwoot_widget.py — Widget de Chatwoot apagado por defecto y cargado a pedido (#261)."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient, Response

from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.generador import generar_sitio_publico
from src.infrastructure.settings.config import config

BASE_URL = "https://datamaq.com.ar"
CHAT = "https://chat.example.test"
JS_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "js"
RUTAS = ["/", "/landing/factor-potencia", "/contact", "/guias/limpieza-condensador-aire-acondicionado"]


def _configurar(monkeypatch: pytest.MonkeyPatch, habilitado: bool) -> None:
    monkeypatch.setattr(config, "CHATWOOT_BASE_URL", CHAT if habilitado else "")
    monkeypatch.setattr(config, "CHATWOOT_WEBSITE_TOKEN", "token-de-prueba" if habilitado else "")
    monkeypatch.setattr(config, "CHATWOOT_ENABLED", habilitado)
    monkeypatch.setattr(config, "ES_WHATSAPP", not habilitado)


async def _pedir(ruta: str) -> Response:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as client:
        return await client.get(ruta)


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("ruta", RUTAS)
async def test_sin_configurar_no_hay_boton_ni_cambios_de_csp(monkeypatch: pytest.MonkeyPatch, ruta: str) -> None:
    _configurar(monkeypatch, False)
    respuesta = await _pedir(ruta)

    assert respuesta.status_code == 200
    assert "chatwoot" not in respuesta.text.lower()
    assert "c-chat-fab" not in respuesta.text
    assert CHAT not in respuesta.headers["content-security-policy"]


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("ruta", RUTAS)
async def test_configurado_muestra_boton_sin_cargar_nada_antes_del_clic(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, ruta: str
) -> None:
    _configurar(monkeypatch, True)
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    generar_sitio_publico(public_dir=tmp_path)
    respuesta = await _pedir(ruta)
    html = respuesta.text

    assert 'data-component="chatwoot-launcher"' in html
    assert f'data-chatwoot-base-url="{CHAT}"' in html
    assert 'data-chatwoot-token="token-de-prueba"' in html
    assert 'aria-label="Chatear con DataMaq"' in html  # la burbuja no lleva texto: el nombre lo da la etiqueta
    assert "<span>Chatear</span>" not in html
    assert html.count('data-component="chatwoot-launcher"') == 1
    assert 'class="c-whatsapp-fab' not in html  # un solo botón flotante (#275)
    # Nada del proveedor en el HTML inicial: ni SDK ni llamada de arranque, y sin cookies.
    assert "sdk.js" not in html
    assert "chatwootSDK" not in html
    assert f'src="{CHAT}' not in html
    assert "set-cookie" not in respuesta.headers
    csp = respuesta.headers["content-security-policy"]
    assert CHAT in csp
    assert "wss://chat.example.test" in csp


_HARNESS = """
const registro = { scripts: [], storage: [], gtag: [], chat: [], run: [], ajustes: [] };
const escuchas = {};
let clic = null;
const boton = {
    dataset: { chatwootBaseUrl: 'https://chat.example.test', chatwootToken: 'tok' },
    addEventListener: (tipo, fn) => { if (tipo === 'click') clic = fn; },
};
const formulario = { getAttribute: (n) => (n === 'data-localidad' ? 'CABA y GBA' : null) };
const espia = (nombre) => ({
    getItem: (k) => { registro.storage.push([nombre, 'get', k]); return k === 'userConsent' ? process.argv[2] : null; },
    setItem: (k) => { registro.storage.push([nombre, 'set', k]); },
    removeItem: (k) => { registro.storage.push([nombre, 'remove', k]); },
});
globalThis.localStorage = espia('local');
globalThis.sessionStorage = espia('session');
globalThis.window = {
    localStorage: globalThis.localStorage,
    location: {
        pathname: '/landing/factor-potencia',
        search: '?utm_campaign=verano',
        href: 'https://datamaq.com.ar/landing/factor-potencia?utm_campaign=verano',
    },
    addEventListener: (tipo, fn) => { escuchas[tipo] = fn; },
    gtag: (...args) => registro.gtag.push(args),
};
globalThis.document = {
    cookie: '',
    querySelector: (s) => {
        if (s === '[data-component="chatwoot-launcher"]') return boton;
        return s === '[data-localidad]' ? formulario : null;
    },
    createElement: () => ({ remove() {} }),
    head: { appendChild: (el) => registro.scripts.push(el) },
};

const { initChatwootLauncher } = await import('./chat/arranque.js');
initChatwootLauncher();
const antes = {
    scripts: registro.scripts.length,
    storage: registro.storage.length,
    gtag: registro.gtag.length,
    cookie: document.cookie,
};

clic();
clic(); // un segundo clic mientras carga no duplica el SDK
const script = registro.scripts[0];
window.chatwootSDK = { run: (o) => { registro.run.push(o); registro.ajustes.push(window.chatwootSettings); } };
script.onload();
window.$chatwoot = {
    setConversationCustomAttributes: (a) => registro.chat.push(['atributos', a]),
    toggle: (estado) => registro.chat.push(['toggle', estado]),
};
escuchas['chatwoot:ready']();
clic(); // con el chat listo, tocar de nuevo alterna abrir y cerrar
console.log(JSON.stringify({
    antes, scripts: registro.scripts.length, src: script.src, run: registro.run,
    chat: registro.chat, gtag: registro.gtag, ajustes: registro.ajustes,
}));
"""


def _ejecutar_launcher(tmp_path: Path, consentimiento: str) -> dict[str, Any]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node no está disponible")
    shutil.copytree(JS_DIR, tmp_path, dirs_exist_ok=True)
    (tmp_path / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    (tmp_path / "harness.js").write_text(_HARNESS, encoding="utf-8")
    proceso = subprocess.run(  # noqa: S603  # binario de node y script propio del test
        [node, "harness.js", consentimiento], cwd=tmp_path, capture_output=True, text=True, timeout=30, check=False
    )
    assert proceso.returncode == 0, proceso.stderr
    return json.loads(proceso.stdout.strip().splitlines()[-1])


def test_antes_del_clic_no_carga_ni_toca_storage_y_al_clic_abre(tmp_path: Path) -> None:
    salida = _ejecutar_launcher(tmp_path, "accepted")

    assert salida["antes"] == {"scripts": 0, "storage": 0, "gtag": 0, "cookie": ""}
    assert salida["scripts"] == 1
    assert salida["src"] == f"{CHAT}/packs/js/sdk.js"
    assert salida["run"] == [{"websiteToken": "tok", "baseUrl": CHAT}]
    atributos = {"pagina_origen": "/landing/factor-potencia", "utm_campaign": "verano", "localidad": "CABA y GBA"}
    assert salida["chat"] == [["atributos", atributos], ["toggle", "open"], ["toggle", "toggle"]]
    # La burbuja propia del SDK va oculta desde antes de run(): el único botón es el de la página.
    assert salida["ajustes"] == [{"hideMessageBubble": True, "position": "right", "type": "standard"}]
    assert [evento[1] for evento in salida["gtag"]] == ["chat_open"]


def test_sin_consentimiento_no_mide_el_chat(tmp_path: Path) -> None:
    salida = _ejecutar_launcher(tmp_path, "rejected")

    assert salida["gtag"] == []
    assert salida["scripts"] == 1  # el chat igual se abre: es un pedido explícito del visitante
