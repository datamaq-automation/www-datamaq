"""tests/e2e/navegador/conftest.py — Sitio servido en local y Chrome para probar lo que ve la persona (#275, #282)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import os
import shutil
import socket
import threading
import time
from collections.abc import Callable, Generator
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.generador import generar_sitio_publico
from src.infrastructure.settings.config import config

CHROME = os.getenv("CHROME_BIN") or shutil.which("google-chrome") or shutil.which("chromium")

# Cada variante es una configuración de despliegue: qué botón flotante muestra el sitio.
VARIANTES: dict[str, dict[str, object]] = {
    "whatsapp": {"ES_WHATSAPP": True, "CHATWOOT_ENABLED": False, "ASISTENTE_HABILITADO": False},
    # Chatwoot configurado pero con ES_WHATSAPP=true: no tiene que aparecer un segundo botón.
    "whatsapp_con_widget": {"ES_WHATSAPP": True, "CHATWOOT_ENABLED": True, "ASISTENTE_HABILITADO": False},
    "chat": {"ES_WHATSAPP": False, "CHATWOOT_ENABLED": True, "ASISTENTE_HABILITADO": False},
    # Panel propio: el widget puede seguir configurado y no se usa.
    "chat_propio": {
        "ES_WHATSAPP": False,
        "CHATWOOT_ENABLED": True,
        "ASISTENTE_HABILITADO": False,
        "CHATWOOT_INBOX_IDENTIFIER": "bandeja-de-prueba",
        "CHATWOOT_API_URL": "https://chat.example.test",
    },
    "asistente": {"ES_WHATSAPP": True, "CHATWOOT_ENABLED": False, "ASISTENTE_HABILITADO": True},
}

AbrirPagina = Callable[..., Page]

AXE = Path(__file__).resolve().parents[3] / "node_modules" / "axe-core" / "axe.min.js"
BUSCAR_VIOLACIONES = """async () => {
    const r = await axe.run(document, {
        runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'],
        resultTypes: ['violations'],
    });
    return r.violations.map((v) => [v.id, v.nodes.length, v.nodes[0].target.join(' ')]);
}"""


def violaciones_de_axe(pagina: Page) -> dict[str, tuple[int, str]]:
    """Regla de axe incumplida -> (cantidad de elementos, selector del primero)."""
    # Las secciones lejanas no se dibujan hasta acercarse: axe leería posiciones estimadas y textos sin pintar.
    pagina.add_style_tag(content="* { content-visibility: visible !important; }")
    pagina.evaluate(AXE.read_text(encoding="utf-8"))
    return {regla: (nodos, ejemplo) for regla, nodos, ejemplo in pagina.evaluate(BUSCAR_VIOLACIONES)}


# Los tests corren con el .env de quien desarrolla: un envío de verdad saldría por su correo o su Telegram.
# El que necesite probar un envío lo intercepta con `page.route` y define `window.__permitirEnvios`.
SIN_ENVIOS = """
navigator.sendBeacon = () => true;
const fetchReal = window.fetch.bind(window);
window.fetch = (url, opciones) =>
    !window.__permitirEnvios && (opciones?.method || 'GET').toUpperCase() !== 'GET'
        ? Promise.reject(new Error('Envío bloqueado en los tests'))
        : fetchReal(url, opciones);
"""


@pytest.fixture(scope="session")
def url_base() -> Generator[str, None, None]:
    """La aplicación real en un puerto libre, en un hilo aparte."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    servidor = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=puerto, log_level="error", lifespan="off"))
    hilo = threading.Thread(target=servidor.run, daemon=True)
    hilo.start()
    limite = time.monotonic() + 10
    while not servidor.started:
        assert time.monotonic() < limite, "El servidor de prueba no arrancó"
        time.sleep(0.05)
    yield f"http://127.0.0.1:{puerto}"
    servidor.should_exit = True
    hilo.join(timeout=5)


@pytest.fixture(scope="session")
def sitios(tmp_path_factory: pytest.TempPathFactory) -> Callable[[str], Path]:
    """Genera public/ una sola vez por variante."""
    generados: dict[str, Path] = {}

    def _sitio(variante: str) -> Path:
        if variante not in generados:
            destino = tmp_path_factory.mktemp(f"public_{variante}")
            generar_sitio_publico(public_dir=destino)
            generados[variante] = destino
        return generados[variante]

    return _sitio


# Alcance de módulo y no de sesión: la API síncrona de Playwright deja un event loop corriendo en el hilo
# mientras está abierta, y eso rompería los tests asíncronos de los otros módulos.
@pytest.fixture(scope="module")
def chrome() -> Generator[Browser, None, None]:
    if CHROME is None:
        # En CI la falta de navegador es un error: un test omitido se vería verde.
        assert not os.getenv("CI"), "Falta Chrome: los tests de navegador no pueden correr"
        pytest.skip("Chrome no está instalado (definí CHROME_BIN para usar otro)")
    with sync_playwright() as pw:
        navegador = pw.chromium.launch(
            executable_path=CHROME,
            # Sin salida a internet: solo resuelve el servidor local.
            args=["--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"],
        )
        yield navegador
        navegador.close()


@pytest.fixture(scope="module")
def contextos(chrome: Browser) -> Generator[Callable[[int, bool], BrowserContext], None, None]:
    """Un contexto por ancho y estado del banner: se reutiliza para aprovechar la caché del navegador."""
    abiertos: dict[tuple[int, bool], BrowserContext] = {}

    def _contexto(ancho: int, banner: bool) -> BrowserContext:
        if (ancho, banner) not in abiertos:
            movil = ancho < 768
            contexto = chrome.new_context(
                viewport={"width": ancho, "height": 844 if movil else 768},
                has_touch=movil,
                is_mobile=movil,
                locale="es-AR",
            )
            contexto.add_init_script(SIN_ENVIOS)
            if not banner:
                contexto.add_init_script("localStorage.setItem('userConsent', 'rejected')")
            abiertos[(ancho, banner)] = contexto
        return abiertos[(ancho, banner)]

    yield _contexto
    for contexto in abiertos.values():
        contexto.close()


@pytest.fixture
def abrir(
    contextos: Callable[[int, bool], BrowserContext],
    url_base: str,
    sitios: Callable[[str], Path],
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[AbrirPagina, None, None]:
    """Devuelve `abrir(ruta, ancho, variante=..., banner=...)`."""
    abiertas: list[Page] = []

    def _abrir(ruta: str, ancho: int, variante: str = "whatsapp", banner: bool = False) -> Page:
        monkeypatch.setattr(config, "CHATWOOT_INBOX_IDENTIFIER", "")
        for nombre, valor in VARIANTES[variante].items():
            monkeypatch.setattr(config, nombre, valor)
        widget = bool(VARIANTES[variante]["CHATWOOT_ENABLED"])
        monkeypatch.setattr(config, "CHATWOOT_BASE_URL", "https://chat.example.test" if widget else "")
        monkeypatch.setattr(config, "CHATWOOT_WEBSITE_TOKEN", "token-de-prueba" if widget else "")
        monkeypatch.setattr(config, "PUBLIC_DIR", str(sitios(variante)))
        pagina = contextos(ancho, banner).new_page()
        abiertas.append(pagina)
        respuesta = pagina.goto(url_base + ruta, wait_until="load")
        assert respuesta is not None
        assert respuesta.status == 200, ruta
        if banner:
            pagina.locator("#cookie-banner.is-visible").wait_for()
        return pagina

    yield _abrir
    for pagina in abiertas:
        pagina.close()
