"""tests/e2e/navegador/test_asistente_panel.py — El panel del asistente se usa con teclado y con lector (#276)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import json

import pytest
from playwright.sync_api import Locator, Page, Route, expect

from tests.e2e.navegador.conftest import AbrirPagina, violaciones_de_axe

TURNO = {
    "id": "s1",
    "estado": "contacto",
    "mensaje": "Dejanos tus datos.",
    "opciones": [{"clave": "a", "etiqueta": "A"}],
}


def _responder(ruta: Route) -> None:
    ruta.fulfill(status=200, content_type="application/json", body=json.dumps(TURNO))


def _panel_con_contacto(abrir: AbrirPagina, ancho: int) -> tuple[Page, Locator, Locator]:
    """Abre el panel con Enter; la API simulada pide los datos de contacto en el primer turno."""
    pagina = abrir("/contact", ancho, "asistente")
    pagina.evaluate("window.__permitirEnvios = true")
    pagina.route("**/api/asistente/**", _responder)
    boton = pagina.locator(".c-asistente-fab")
    boton.focus()
    pagina.keyboard.press("Enter")
    panel = pagina.locator("#dm-asistente-panel")
    expect(panel).to_be_visible()
    expect(panel.locator("form")).to_be_visible()
    return pagina, boton, panel


@pytest.mark.parametrize("cierre", ["Escape", "boton"])
def test_al_cerrar_el_foco_vuelve_al_boton_que_lo_abrio(abrir: AbrirPagina, cierre: str) -> None:
    pagina, boton, panel = _panel_con_contacto(abrir, 390)
    expect(pagina.locator("#dm-asistente-input")).to_be_focused()
    if cierre == "Escape":
        pagina.keyboard.press("Escape")
    else:
        panel.get_by_role("button", name="Cerrar asistente").click()
    expect(panel).to_be_hidden()
    expect(boton).to_be_focused()
    expect(boton).to_have_attribute("aria-expanded", "false")
    # El nombre accesible empieza por el texto visible: así también se lo puede activar por voz (WCAG 2.5.3).
    expect(boton).to_have_accessible_name("Asistente IA")


@pytest.mark.parametrize("ancho", [320, 390, 1366])
def test_campos_etiquetados_y_controles_comodos(abrir: AbrirPagina, ancho: int) -> None:
    pagina, _, panel = _panel_con_contacto(abrir, ancho)
    campos = {c.get_attribute("name"): c for c in panel.locator("form input").all()}
    sin_etiqueta = [n for n, c in campos.items() if not c.evaluate("e => e.labels[0]?.offsetHeight > 0")]
    assert sin_etiqueta == []
    tipos = {n: (c.get_attribute("type"), c.get_attribute("autocomplete")) for n, c in campos.items()}
    assert tipos == {
        "nombre": ("text", "name"),
        "contacto": ("tel", "tel"),
        "email": ("email", "email"),
        "empresa": ("text", "organization"),
    }

    cerrar = panel.get_by_role("button", name="Cerrar asistente").bounding_box()
    assert cerrar is not None
    assert min(cerrar["width"], cerrar["height"]) >= 44
    if ancho < 768:
        # Con menos de 16 px, Safari de iOS amplía la página al enfocar el campo.
        letras = panel.locator("input").evaluate_all("es => es.map(e => parseFloat(getComputedStyle(e).fontSize))")
        assert min(letras) >= 16

    # Aun con el formulario a la vista, el campo de mensaje no queda recortado por el panel.
    caja, enviar = panel.bounding_box(), pagina.locator("#dm-asistente-enviar").bounding_box()
    assert caja is not None
    assert enviar is not None
    assert enviar["y"] + enviar["height"] <= caja["y"] + caja["height"]
    assert violaciones_de_axe(pagina) == {}
