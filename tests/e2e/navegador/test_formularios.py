"""tests/e2e/navegador/test_formularios.py — Qué pasa al enviar sin datos, con error y con éxito (#277)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from typing import Any

import pytest
from playwright.sync_api import Page, Route, expect

from tests.e2e.navegador.conftest import AbrirPagina

SIGUIENTE = "#contenido-principal .c-contact__btn--next"


def _interceptar(pagina: Page, estado: int) -> list[Any]:
    """Responde por el servidor: ningún envío llega a la aplicación."""
    enviados: list[Any] = []

    def _responder(ruta: Route) -> None:
        enviados.append(ruta.request.post_data_json)
        ruta.fulfill(status=estado, json={"submitStatus": "success"})

    pagina.route("**/api/v1/contact", _responder)
    pagina.evaluate("""() => {
        window.__permitirEnvios = true;
        window.__eventos = [];
        window.gtag = (...a) => window.__eventos.push(a[1]);
    }""")
    return enviados


def _ultimo_paso(pagina: Page) -> None:
    pagina.locator(SIGUIENTE).click()
    pagina.locator(SIGUIENTE).click()


def test_sin_contacto_no_se_envia_y_el_foco_va_al_error(abrir: AbrirPagina) -> None:
    pagina = abrir("/contact", 390)
    enviados = _interceptar(pagina, 201)
    _ultimo_paso(pagina)
    pagina.locator(SIGUIENTE).click()

    email = pagina.locator("#contacto-email")
    expect(email).to_be_focused()
    expect(email).to_have_attribute("aria-invalid", "true")
    expect(email).to_have_accessible_description(re.compile("^Dejanos un email o un teléfono para poder responderte."))
    # La etiqueta tiene que verse: el encabezado fijo tapa la franja de arriba. Se espera la posición
    # final, porque el desplazamiento es animado.
    pagina.wait_for_function(
        """() => document.querySelector('label[for="contacto-email"]').getBoundingClientRect().top
            >= document.querySelector('header').getBoundingClientRect().bottom""",
        timeout=5000,
    )
    assert enviados == []
    assert pagina.evaluate("window.__eventos") == []

    # Al completar uno de los dos el error se va y se puede enviar.
    pagina.locator("#contacto-telefono").fill("11 5555-0000")
    pagina.locator(SIGUIENTE).click()
    exito = pagina.get_by_role("status").filter(has_text="¡Consulta enviada con éxito!")
    expect(exito).to_be_focused()
    assert [e["phone"] for e in enviados] == ["11 5555-0000"]
    assert "generate_lead" in pagina.evaluate("window.__eventos")


def test_ningun_campo_de_contacto_dice_opcional(abrir: AbrirPagina) -> None:
    pagina = abrir("/contact", 390)
    _ultimo_paso(pagina)
    for campo in ("#contacto-email", "#contacto-telefono"):
        expect(pagina.locator(campo)).to_have_accessible_description("Con uno de los dos alcanza")


def test_el_cambio_de_paso_lleva_el_foco_al_titulo_nuevo(abrir: AbrirPagina) -> None:
    pagina = abrir("/contact", 390)
    assert pagina.evaluate("document.activeElement === document.body")  # al cargar no roba el foco
    pagina.locator(SIGUIENTE).click()
    expect(pagina.locator(".c-contact__step-title").nth(1)).to_be_focused()


def test_un_error_del_servidor_se_anuncia_y_no_cuenta_como_conversion(abrir: AbrirPagina) -> None:
    pagina = abrir("/contact", 390)
    _interceptar(pagina, 422)
    _ultimo_paso(pagina)
    pagina.locator("#contacto-email").fill("persona@example.com")
    pagina.locator(SIGUIENTE).click()
    expect(pagina.get_by_role("alert")).to_contain_text("Hubo un inconveniente")
    assert pagina.evaluate("window.__eventos") == []


@pytest.mark.parametrize("ruta", ["/landing/factor-potencia", "/landing/calidad-energia"])
def test_las_landings_respetan_sus_campos_obligatorios(abrir: AbrirPagina, ruta: str) -> None:
    pagina = abrir(ruta, 390)
    enviados = _interceptar(pagina, 201)
    formulario = pagina.locator('form[data-component="contact-form"]').first
    formulario.locator('button[type="submit"]').click()
    expect(formulario.locator("[aria-invalid=true]").first).to_be_focused()
    assert enviados == []
    assert "?" not in pagina.url  # no hubo envío nativo del formulario


# Lo que cada landing pide además de los datos comunes, y con qué nombre tiene que llegar.
LANDINGS = {
    "/landing/calidad-energia": ("landing_calidad_energia", {"nivel_tension": "Nivel de Tensión / Suministro"}),
    "/landing/montaje-electromecanico-bt": (
        "landing_obras_montaje",
        {"tipo_obra": "Tipo de Proyecto", "potencia_estimada": "Potencia Estimada (kVA)"},
    ),
    "/landing/planos-electricos": ("landing_planos_electricos", {"tableros_estimados": "Cant. de Tableros"}),
    "/landing/eficiencia-energetica": ("landing_eficiencia_energetica", {}),
}


@pytest.mark.parametrize("ruta", LANDINGS)
def test_lo_que_la_landing_pide_llega_en_la_consulta(abrir: AbrirPagina, ruta: str) -> None:
    """Se pedían seis campos que nunca se enviaban, entre ellos el mensaje de una landing (#283)."""
    origen, propios = LANDINGS[ruta]
    pagina = abrir(ruta, 390)
    enviados = _interceptar(pagina, 201)
    formulario = pagina.locator('form[data-component="contact-form"]')
    expect(formulario).to_have_count(1)
    expect(formulario.locator(".cf-turnstile")).to_have_count(1)
    formulario.locator('[name="nombre"]').fill("Prueba Automática")
    formulario.locator('[name="telefono"]').fill("11 5555-0000")
    formulario.locator('[name="empresa"]').fill("Planta de prueba")
    # Una lista sin tocar no se manda como si fuera una respuesta.
    assert formulario.locator("select").evaluate_all("ls => ls.map(l => l.value).filter(Boolean)") == []
    esperado: list[str] = []
    for nombre, etiqueta in propios.items():
        campo = formulario.locator(f'[name="{nombre}"]')
        campo.select_option(index=1)
        esperado.append(f"{etiqueta}: {campo.input_value()}")
    for lista in formulario.locator("select").all():
        if not lista.input_value():
            lista.select_option(index=1)
    if ruta.endswith("planos-electricos"):
        formulario.get_by_label("Sí (Edenor/ART)").check()
        esperado.append("¿Requiere Firma Matriculada?: si")
    else:
        formulario.locator("textarea").fill("Mensaje de la prueba")
        esperado.append("Mensaje de la prueba")
    formulario.locator('button[type="submit"]').click()
    expect(pagina.get_by_role("status").filter(has_text="enviada con éxito")).to_be_visible()
    assert len(enviados) == 1
    assert enviados[0]["leadSource"] == origen
    assert [e for e in esperado if e not in enviados[0]["comment"]] == []
