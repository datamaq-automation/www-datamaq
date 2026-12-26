"""tests/e2e/navegador/test_flotantes.py — Los botones flotantes se ven enteros y hay uno solo (#275)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any

import pytest
from playwright.sync_api import expect

from tests.e2e.navegador.conftest import AbrirPagina

ANCHOS = [320, 390, 800, 1366]
RUTAS = [
    "/",
    "/contact",
    "/landing/factor-potencia",
    "/landing/instalacion-powermeter",
    "/industria/grafica",
    "/guias/detectar-potencia-contratada-de-mas",
    "/cursos/entende-tu-factura-energia",
]

# Porcentaje de cada botón que otro elemento le tapa, muestreado cada 4 px. No alcanza con comparar
# rectángulos: lo que importa es qué recibe el toque en cada punto.
MEDIR_TAPADO = """(selectores) => {
    const visible = (e) => {
        const s = getComputedStyle(e), r = e.getBoundingClientRect();
        return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0;
    };
    const salida = {};
    for (const selector of selectores) {
        const e = document.querySelector(selector);
        if (!e || !visible(e)) continue;
        const r = e.getBoundingClientRect();
        const radio = Math.min(parseFloat(getComputedStyle(e).borderTopLeftRadius) || 0, r.width / 2, r.height / 2);
        let total = 0, tapados = 0;
        for (let x = r.left + 2; x < r.right; x += 4) {
            for (let y = r.top + 2; y < r.bottom; y += 4) {
                // Fuera de la esquina redondeada el botón no existe.
                const dx = Math.max(r.left + radio - x, x - (r.right - radio), 0);
                const dy = Math.max(r.top + radio - y, y - (r.bottom - radio), 0);
                if (Math.hypot(dx, dy) > radio - 1 && dx && dy) continue;
                total += 1;
                const encima = document.elementFromPoint(x, y);
                if (!encima || !e.contains(encima)) tapados += 1;
            }
        }
        salida[selector] = Math.round(100 * tapados / total);
    }
    return salida;
}"""

BOTONES = [".c-whatsapp-fab", ".c-chat-fab", ".c-asistente-fab"]


def _tapado(pagina: Any, *extra: str) -> dict[str, int]:
    return pagina.evaluate(MEDIR_TAPADO, [*BOTONES, *extra])


@pytest.mark.parametrize("banner", [False, True], ids=["sin_banner", "con_banner"])
@pytest.mark.parametrize("ancho", ANCHOS)
@pytest.mark.parametrize(
    ("variante", "rutas"),
    [("whatsapp", RUTAS), ("chat", ["/contact", RUTAS[2], RUTAS[4]]), ("asistente", ["/contact", RUTAS[2], RUTAS[5]])],
    ids=["whatsapp", "chat", "asistente"],
)
def test_nada_tapa_a_los_botones_flotantes(
    abrir: AbrirPagina, variante: str, rutas: list[str], ancho: int, banner: bool
) -> None:
    # Con el banner a la vista el dock queda debajo a propósito: primero se decide sobre las cookies.
    extra = [] if banner else [".c-home-dock"]
    medido = {ruta: _tapado(abrir(ruta, ancho, variante, banner), *extra) for ruta in rutas}
    assert any(medido.values())
    assert {r: {b: p for b, p in m.items() if p} for r, m in medido.items() if any(m.values())} == {}


@pytest.mark.parametrize(
    ("variante", "esperado"),
    [("whatsapp", ".c-whatsapp-fab"), ("whatsapp_con_widget", ".c-whatsapp-fab"), ("chat", ".c-chat-fab")],
)
def test_hay_un_solo_boton_flotante_segun_es_whatsapp(abrir: AbrirPagina, variante: str, esperado: str) -> None:
    # En celular puede estar cediendo el lugar; en tableta se ve siempre.
    for ruta in ("/", "/contact", "/landing/factor-potencia"):
        assert list(_tapado(abrir(ruta, 800, variante))) == [esperado], ruta


ASPECTO = """e => {
    const s = getComputedStyle(e), c = e.getBoundingClientRect(), i = e.querySelector("svg").getBoundingClientRect();
    return [c.x, c.y, c.width, c.height, i.width, s.backgroundColor, s.color, s.borderRadius,
        e.querySelector("path").getAttribute("d"), e.textContent.trim()];
}"""


@pytest.mark.parametrize("ancho", [320, 1366])
def test_la_burbuja_es_la_misma_en_modo_chat_y_en_modo_whatsapp(abrir: AbrirPagina, ancho: int) -> None:
    whatsapp = abrir("/contact", ancho, "whatsapp").locator(".c-whatsapp-fab").evaluate(ASPECTO)
    chat = abrir("/contact", ancho, "chat").locator(".c-chat-fab").evaluate(ASPECTO)
    assert chat == whatsapp
    assert chat[2] == chat[3] >= 48


@pytest.mark.parametrize("ancho", [320, 390])
def test_con_el_banner_el_boton_flotante_cede_ante_la_accion_principal(abrir: AbrirPagina, ancho: int) -> None:
    pagina = abrir("/landing/factor-potencia", ancho, banner=True)
    fab = pagina.locator(".c-whatsapp-fab")
    accion = pagina.locator("main [data-cta], main .tw\\:btn-primary").first
    pagina.wait_for_timeout(200)  # el observador de visibilidad responde en el cuadro siguiente
    caja_accion, caja_fab = accion.bounding_box(), fab.bounding_box()
    assert caja_accion is not None
    assert caja_fab is not None
    se_pisan = (
        caja_accion["y"] < caja_fab["y"] + caja_fab["height"]
        and caja_fab["y"] < caja_accion["y"] + caja_accion["height"]
    )
    assert not (fab.is_visible() and se_pisan)
    # Al pasar la acción principal vuelve: quien ignora el banner no pierde la vía de contacto.
    pagina.evaluate("window.scrollTo({ top: 1500, behavior: 'instant' })")
    expect(fab).to_be_visible()


PISADOS = """() => {
    const boton = document.querySelector('.c-chat-fab, .c-whatsapp-fab');
    if (getComputedStyle(boton).visibility === 'hidden') return [];
    const b = boton.getBoundingClientRect();
    return [...document.querySelectorAll('main input, main select, main textarea, main button, main [data-cta]')]
        .filter((e) => {
            const r = e.getBoundingClientRect();
            return r.width && r.left < b.right && r.right > b.left && r.top < b.bottom && r.bottom > b.top;
        })
        .map((e) => e.name || e.textContent.trim());
}"""


@pytest.mark.parametrize("alto", [740, 844])
@pytest.mark.parametrize("ruta", ["/contact", "/landing/factor-potencia"])
def test_en_celular_no_pisa_campos_ni_botones(abrir: AbrirPagina, ruta: str, alto: int) -> None:
    pagina = abrir(ruta, 390, "chat")
    pagina.set_viewport_size({"width": 360 if alto == 740 else 390, "height": alto})
    fin = pagina.evaluate("document.documentElement.scrollHeight - innerHeight")
    visto = False
    for y in range(0, min(fin, 4000), 150):
        pagina.evaluate("y => window.scrollTo({ top: y, behavior: 'instant' })", y)
        pagina.wait_for_timeout(60)  # el observador responde en el cuadro siguiente
        assert pagina.evaluate(PISADOS) == [], y
        visto = visto or pagina.locator(".c-chat-fab").is_visible()
    assert visto, "el botón no puede quedar oculto en toda la página"


def test_el_panel_del_asistente_entra_entero_en_la_pantalla(abrir: AbrirPagina) -> None:
    pagina = abrir("/", 390, "asistente")
    pagina.locator(".c-asistente-fab").click()
    caja = pagina.locator("#dm-asistente-panel").bounding_box()
    assert caja is not None
    assert caja["x"] >= 0
    assert caja["y"] >= 0
    assert caja["x"] + caja["width"] <= 390


def test_con_el_asistente_abierto_no_cede_el_lugar(abrir: AbrirPagina) -> None:
    """El panel vive junto al botón: si cediera, desaparecería mientras la persona escribe."""
    pagina = abrir("/", 390, "asistente")
    pagina.locator(".c-asistente-fab").click()
    cedio = False
    for y in range(0, 4000, 150):
        pagina.evaluate("y => window.scrollTo({ top: y, behavior: 'instant' })", y)
        pagina.wait_for_timeout(60)
        cedio = cedio or pagina.evaluate("document.body.classList.contains('flotante-cede')")
        assert pagina.locator("#dm-asistente-panel").is_visible(), y
    assert cedio, "el recorrido no pasó por ningún control"
