"""tests/e2e/navegador/test_chat_propio.py — El panel de chat como lo usa una persona, primero en celular."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
import time
from collections.abc import Generator

import httpx
import pytest
from playwright.sync_api import Page, expect

from src.domain.chat.entities import LINEAS
from src.infrastructure.composicion.chat import crear_chat_web
from src.infrastructure.fastapi import middleware
from src.infrastructure.fastapi.app import app
from tests.e2e.chatwoot_falso import ChatwootFalso
from tests.e2e.navegador.conftest import AbrirPagina, violaciones_de_axe

BURBUJAS = ".c-chat__burbuja:not([data-chat-saludo])"
OPCIONES = {"items": [{"title": "Factor de potencia", "value": "fp"}, {"title": "Otra consulta", "value": "otra"}]}


@pytest.fixture
def chatwoot() -> Generator[ChatwootFalso, None, None]:
    falso = ChatwootFalso()
    app.dependency_overrides[crear_chat_web] = falso.controlador
    middleware._rate_store.clear()  # pyright: ignore[reportPrivateUsage]
    yield falso
    app.dependency_overrides.pop(crear_chat_web)


def _abrir_chat(abrir: AbrirPagina, ancho: int) -> Page:
    pagina = abrir("/", ancho, variante="chat_propio")
    pagina.context.clear_cookies()
    pagina.evaluate("window.__permitirEnvios = true")
    pagina.locator(".c-chat-fab").click()
    expect(pagina.locator("#dm-chat")).to_be_visible()
    return pagina


def _escribir(pagina: Page, texto: str) -> None:
    pagina.locator("[data-chat-campo]").fill(texto)
    pagina.keyboard.press("Enter")


def test_no_se_descarga_nada_del_chat_antes_del_clic(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    pagina = abrir("/", 390, variante="chat_propio")
    pedidos: list[str] = []
    pagina.on("request", lambda r: pedidos.append(r.url))
    pagina.reload(wait_until="load")
    assert not [u for u in pedidos if "conversacion.js" in u or "/api/chat" in u or "chat.example.test" in u]
    assert "chatwoot-token" not in pagina.content()


@pytest.mark.parametrize("modulo", ["app.js", "chat/arranque.js"])
def test_sin_el_javascript_del_sitio_el_boton_lleva_a_whatsapp(
    chatwoot: ChatwootFalso, abrir: AbrirPagina, modulo: str
) -> None:
    pagina = abrir("/", 390, variante="chat_propio")
    pagina.route("https://wa.me/**", lambda r: r.fulfill(body="WhatsApp"))
    pagina.route(f"**/static/js/{modulo}*", lambda r: r.abort())
    pagina.reload(wait_until="load")
    pagina.locator(".c-chat-fab").click()
    pagina.wait_for_url("https://wa.me/*")


def test_conversar_con_opciones_y_retomar_al_volver(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    chatwoot.respuestas = [
        {"texto": "¿Sobre qué servicio es?", "content_attributes": OPCIONES},
        {"texto": "Perfecto."},
    ]
    pagina = _abrir_chat(abrir, 390)
    burbujas = pagina.locator(BURBUJAS)
    _escribir(pagina, "Hola")
    expect(burbujas).to_have_count(2)
    pagina.get_by_role("button", name="Factor de potencia").click()
    expect(burbujas).to_have_count(4)
    expect(pagina.locator(".c-chat__opcion")).to_have_count(0)
    chatwoot.contestar("Te escribe el técnico: https://datamaq.com.ar/casos.")
    expect(burbujas).to_have_count(5)
    expect(burbujas.last.locator("a")).to_have_attribute("href", "https://datamaq.com.ar/casos")

    pagina.reload(wait_until="load")
    pagina.locator(".c-chat-fab").click()
    expect(burbujas).to_have_count(5)


def _claves(pagina: Page) -> set[str]:
    return set(pagina.evaluate("[...Object.keys(localStorage), ...Object.keys(sessionStorage)]"))


@pytest.mark.parametrize("consentimiento", ["accepted", "rejected"])
def test_guarda_en_el_navegador_solo_lo_que_declara_privacidad(
    chatwoot: ChatwootFalso, abrir: AbrirPagina, consentimiento: str
) -> None:
    """Si esto cambia, hay que corregir la sección 7 de /privacidad (data/content/legal.yaml)."""
    chatwoot.respuestas = [{"texto": "Listo.", "content_attributes": {"datamaq_evento": "consulta_registrada"}}]
    pagina = _abrir_chat(abrir, 390)
    pagina.evaluate("c => { localStorage.setItem('userConsent', c); window.gtag = () => {}; }", consentimiento)
    expect(pagina.locator(".c-chat__opcion")).to_have_count(len(LINEAS))
    antes = _claves(pagina)
    assert pagina.context.cookies() == []

    _escribir(pagina, "Hola")
    expect(pagina.locator(BURBUJAS)).to_have_count(2)
    (cookie,) = pagina.context.cookies()
    assert cookie.get("name") == "cw_conversation"
    assert 364 < (cookie.get("expires", 0) - time.time()) / 86400 <= 365
    ((_, conversacion),) = chatwoot.conversaciones
    marca = {f"dm_chat_registrado_{conversacion}"} if consentimiento == "accepted" else set[str]()
    assert _claves(pagina) - antes == marca


def test_en_celular_ocupa_la_pantalla_y_atras_lo_cierra(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    pagina = _abrir_chat(abrir, 390)
    panel = pagina.locator("#dm-chat")
    caja = panel.bounding_box()
    assert caja is not None
    assert (caja["x"], caja["y"], caja["width"], caja["height"]) == (0, 0, 390, 844)
    assert pagina.locator("[data-chat-campo]").evaluate("e => parseFloat(getComputedStyle(e).fontSize)") >= 16
    url = pagina.url
    pagina.evaluate("history.back()")
    expect(panel).to_be_hidden()
    assert pagina.url == url


def test_en_escritorio_flota_sin_tapar_el_boton(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    pagina = _abrir_chat(abrir, 1366)
    panel, boton = pagina.locator("#dm-chat").bounding_box(), pagina.locator(".c-chat-fab").bounding_box()
    assert panel is not None
    assert boton is not None
    assert panel["y"] >= 0
    assert panel["y"] + panel["height"] <= boton["y"]
    pagina.keyboard.press("Escape")
    expect(pagina.locator("#dm-chat")).to_be_hidden()
    expect(pagina.locator(".c-chat-fab")).to_be_focused()


def test_un_envio_fallido_se_puede_reintentar(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    pagina = _abrir_chat(abrir, 390)
    chatwoot.caido = True
    _escribir(pagina, "Hola")
    reintentar = pagina.locator(".c-chat__reintentar")
    expect(reintentar).to_be_visible()
    expect(pagina.locator("[data-chat-whatsapp]")).to_be_visible()
    chatwoot.caido = False
    reintentar.click()
    expect(reintentar).to_have_count(0)
    # La burbuja reaparece antes de que el servidor conteste: la tilde confirma el envío.
    expect(pagina.locator(BURBUJAS)).to_contain_text("✓")
    expect(pagina.locator(BURBUJAS)).to_have_count(1)
    assert len(chatwoot.conversaciones) == 1


def test_con_el_crm_caido_el_contacto_queda_registrado_y_no_se_pierde_el_texto(
    chatwoot: ChatwootFalso, abrir: AbrirPagina
) -> None:
    pagina = _abrir_chat(abrir, 390)
    chatwoot.falla = httpx.Response(502, text="<html></html>")
    _escribir(pagina, "No enfría el aire")
    aviso, whatsapp = pagina.locator("[data-chat-error]"), pagina.locator("[data-chat-whatsapp]")
    expect(aviso).to_contain_text("Escribí tu teléfono o email")
    # La lectura siguiente sale bien (no hay conversación que pedir) y no tiene que esconder la salida.
    pagina.wait_for_timeout(3500)
    expect(whatsapp).to_be_visible()
    expect(aviso).to_contain_text("Escribí tu teléfono o email")
    expect(pagina.locator(BURBUJAS)).to_contain_text("No enfría el aire")
    _escribir(pagina, "11 5555-1234")
    expect(pagina.locator(BURBUJAS).last).to_contain_text("recibimos tu consulta")
    expect(pagina.locator(".c-chat__reintentar")).to_have_count(0)
    expect(aviso).to_be_empty()
    [consulta] = chatwoot.consultas.recibidas
    assert consulta.comment.endswith("\nNo enfría el aire\n11 5555-1234")
    # Lo que agregue después también se guarda, sin pedirle el contacto de nuevo.
    _escribir(pagina, "Es en Garín")
    expect(pagina.locator(BURBUJAS).filter(has_text="recibimos tu consulta")).to_have_count(2)
    assert chatwoot.consultas.recibidas[1].comment.endswith("]\nEs en Garín")
    assert chatwoot.consultas.recibidas[1].phone == "11 5555-1234"


def test_dos_mensajes_seguidos_con_el_crm_lento_se_registran_juntos(
    chatwoot: ChatwootFalso, abrir: AbrirPagina
) -> None:
    pagina = _abrir_chat(abrir, 390)
    chatwoot.demora, chatwoot.plazo = 5, 1
    _escribir(pagina, "No enfría el aire")
    _escribir(pagina, "11 5555-1234")
    expect(pagina.locator(BURBUJAS).last).to_contain_text("recibimos tu consulta")
    [consulta] = chatwoot.consultas.recibidas
    assert consulta.comment.endswith("\nNo enfría el aire\n11 5555-1234")
    expect(pagina.locator(".c-chat__reintentar")).to_have_count(0)
    expect(pagina.locator("[data-chat-error]")).to_be_empty()


def test_un_mensaje_que_llego_tarde_no_se_ofrece_reintentar(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    pagina = _abrir_chat(abrir, 390)
    _escribir(pagina, "Hola")
    expect(pagina.locator(BURBUJAS)).to_contain_text("✓")
    chatwoot.falla_al_enviar = chatwoot.guarda_igual = True
    _escribir(pagina, "Garín")
    expect(pagina.locator(BURBUJAS)).to_have_count(2)
    expect(pagina.locator(BURBUJAS).last).to_contain_text("✓")
    expect(pagina.locator(".c-chat__reintentar")).to_have_count(0)
    expect(pagina.locator("[data-chat-whatsapp]")).to_be_hidden()
    expect(pagina.locator("[data-chat-error]")).to_be_empty()
    # Registrado sin el CRM, pero el CRM también lo tenía: se ve una sola vez.
    _escribir(pagina, "11 5555-1234")
    expect(pagina.locator(BURBUJAS).filter(has_text="recibimos tu consulta")).to_have_count(1)
    pagina.wait_for_timeout(3500)
    expect(pagina.locator(BURBUJAS).filter(has_text="11 5555-1234")).to_have_count(1)


def test_si_el_crm_se_cae_a_mitad_de_la_conversacion(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    pagina = _abrir_chat(abrir, 390)
    _escribir(pagina, "Hola")
    expect(pagina.locator(BURBUJAS)).to_contain_text("✓")
    chatwoot.falla = httpx.Response(502, text="<html></html>")
    expect(pagina.locator("[data-chat-error]")).to_contain_text("Sin conexión con el chat")
    expect(pagina.locator("[data-chat-whatsapp]")).to_be_visible()
    chatwoot.falla = None
    expect(pagina.locator("[data-chat-error]")).to_be_empty()
    expect(pagina.locator("[data-chat-whatsapp]")).to_be_hidden()


def test_el_html_ajeno_se_muestra_como_texto(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    chatwoot.respuestas = [{"texto": "<img src=x onerror=alert(1)>"}]
    pagina = _abrir_chat(abrir, 390)
    _escribir(pagina, "<b>hola</b>")
    expect(pagina.locator(BURBUJAS)).to_have_count(2)
    assert pagina.locator(".c-chat__burbuja :is(img, b)").count() == 0


def test_adjuntar_un_pdf(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    pagina = _abrir_chat(abrir, 390)
    entrada = pagina.locator("[data-chat-archivo]")
    entrada.set_input_files({"name": "nota.txt", "mimeType": "text/plain", "buffer": b"hola"})
    aviso = pagina.locator("[data-chat-error]")
    expect(aviso).to_contain_text("PDF")
    # Las lecturas que siguen no lo borran.
    for _ in range(2):
        with pagina.expect_response("**/api/chat/mensajes*") as lectura:
            pass
        lectura.value.finished()
    expect(aviso).to_contain_text("PDF")
    entrada.set_input_files({"name": "factura.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4"})
    expect(pagina.locator(".c-chat__burbuja a")).to_contain_text("factura.pdf")
    expect(aviso).to_be_empty()


@pytest.mark.parametrize("ancho", [320, 390, 1366])
def test_accesible_y_sin_desborde(chatwoot: ChatwootFalso, abrir: AbrirPagina, ancho: int) -> None:
    chatwoot.respuestas = [{"texto": "Recibido."}, {"texto": "¿Sobre qué servicio es?", "content_attributes": OPCIONES}]
    pagina = _abrir_chat(abrir, ancho)
    pagina.locator("[data-chat-archivo]").set_input_files(
        {"name": "factura.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4"}
    )
    expect(pagina.locator(".c-chat__burbuja--propia a")).to_be_visible()
    _escribir(pagina, "Palabra" * 30)
    expect(pagina.locator(".c-chat__opcion")).to_have_count(2)
    assert pagina.locator("[data-chat-mensajes]").evaluate("e => e.scrollWidth - e.clientWidth") <= 0
    assert violaciones_de_axe(pagina) == {}


def test_con_el_teclado_abierto_se_sigue_viendo_la_conversacion(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    """El teclado deja unos 400 px: cinco opciones no pueden ocuparlos todos."""
    cinco = {"items": [{"title": f"Opción número {n}", "value": str(n)} for n in range(5)]}
    chatwoot.respuestas = [{"texto": "¿Sobre qué servicio es?", "content_attributes": cinco}]
    pagina = _abrir_chat(abrir, 390)
    expect(pagina.locator("[data-chat-campo]")).not_to_be_focused()
    _escribir(pagina, "Hola")
    expect(pagina.locator(".c-chat__opcion")).to_have_count(5)
    pagina.locator("#dm-chat").evaluate("e => e.style.setProperty('--chat-alto', '400px')")
    caja = pagina.locator("[data-chat-mensajes]").bounding_box()
    assert caja is not None
    assert caja["height"] >= 80


def test_con_el_teclado_abierto_el_saludo_se_lee_entero(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    pagina = _abrir_chat(abrir, 390)
    expect(pagina.locator(".c-chat__opcion")).to_have_count(len(LINEAS))
    pagina.set_viewport_size({"width": 360, "height": 440})
    # El panel se acomoda con el evento `resize`, que llega después: desplazar o medir antes toma el tamaño viejo.
    expect(pagina.locator("#dm-chat")).to_have_attribute("style", re.compile(r"--chat-alto: 440px"))
    pagina.locator("[data-chat-mensajes]").evaluate("e => { e.scrollTop = e.scrollHeight; }")
    lista = pagina.locator("[data-chat-mensajes]").bounding_box()
    saludo = pagina.locator("[data-chat-saludo]").bounding_box()
    assert lista is not None
    assert saludo is not None
    assert lista["y"] <= saludo["y"]
    assert saludo["y"] + saludo["height"] <= lista["y"] + lista["height"]
    pagina.set_viewport_size({"width": 390, "height": 844})


def test_el_bot_habla_primero_sin_crear_una_conversacion(chatwoot: ChatwootFalso, abrir: AbrirPagina) -> None:
    pagina = _abrir_chat(abrir, 390)
    expect(pagina.locator("[data-chat-saludo]")).to_contain_text("asistente")
    expect(pagina.locator(".c-chat__opcion")).to_have_count(len(LINEAS))
    assert chatwoot.conversaciones == {}
    pagina.locator(".c-chat__opcion").first.click()
    expect(pagina.locator(BURBUJAS)).to_have_count(1)
    expect(pagina.locator(".c-chat__opcion")).to_have_count(0)


@pytest.mark.parametrize("ancho", [320, 1366])
def test_ninguna_opcion_corta_su_texto(chatwoot: ChatwootFalso, abrir: AbrirPagina, ancho: int) -> None:
    pagina = _abrir_chat(abrir, ancho)
    opciones = pagina.locator(".c-chat__opcion")
    expect(opciones).to_have_count(len(LINEAS))
    assert opciones.evaluate_all("l => l.filter(e => e.scrollHeight > e.clientHeight).map(e => e.textContent)") == []
