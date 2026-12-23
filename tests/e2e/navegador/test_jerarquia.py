"""tests/e2e/navegador/test_jerarquia.py — El tamaño de los títulos dice lo mismo que la estructura (#279)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from tests.e2e.navegador.conftest import AbrirPagina

# Palabras que ocupan más de una línea: el navegador las cortó.
PALABRAS_PARTIDAS = """(titulos) => titulos.flatMap((titulo) => {
    const partidas = [];
    const recorrido = document.createTreeWalker(titulo, NodeFilter.SHOW_TEXT);
    while (recorrido.nextNode()) {
        const texto = recorrido.currentNode;
        for (const palabra of texto.data.matchAll(/[^\\s\\/-]+/g)) {
            const rango = document.createRange();
            rango.setStart(texto, palabra.index);
            rango.setEnd(texto, palabra.index + palabra[0].length);
            const lineas = new Set([...rango.getClientRects()].map((r) => Math.round(r.top)));
            if (lineas.size > 1) partidas.push(palabra[0]);
        }
    }
    return partidas;
})"""

LETRA = "(titulos) => titulos.map((t) => parseFloat(getComputedStyle(t).fontSize))"


@pytest.mark.parametrize("ancho", [320, 360, 390, 1366])
@pytest.mark.parametrize("ruta", ["/", "/contact", "/buenos-aires/campana/campana"])
def test_ninguna_palabra_de_los_titulos_se_parte(abrir: AbrirPagina, ruta: str, ancho: int) -> None:
    pagina = abrir(ruta, ancho)
    pagina.add_style_tag(content="* { content-visibility: visible !important; }")
    assert pagina.locator("main h1:visible, main h2:visible").evaluate_all(PALABRAS_PARTIDAS) == []


@pytest.mark.parametrize("ancho", [390, 1366])
def test_el_h1_de_contacto_es_el_titulo_mas_grande(abrir: AbrirPagina, ancho: int) -> None:
    pagina = abrir("/contact", ancho)
    h1 = pagina.locator("h1").evaluate_all(LETRA)
    otros = pagina.locator("main h2:visible, main h3:visible").evaluate_all(LETRA)
    assert len(h1) == 1
    assert h1[0] >= 24
    assert h1[0] > max(otros)


def test_contacto_no_repite_el_titulo_ni_la_bajada(abrir: AbrirPagina) -> None:
    pagina = abrir("/contact", 390)
    titulo = pagina.locator("h1").inner_text()
    assert "Arranquemos. con" not in titulo
    for texto in (titulo, pagina.locator(".c-contact-hero__subtitle").inner_text()):
        assert pagina.locator("main").inner_text().count(texto) == 1


def test_el_primer_campo_de_contacto_se_ve_sin_desplazarse(abrir: AbrirPagina) -> None:
    pagina = abrir("/contact", 390)
    campo = pagina.locator("#contacto-nombre").bounding_box()
    dock = pagina.locator(".c-home-dock").bounding_box()
    assert campo is not None
    assert dock is not None
    assert campo["y"] + campo["height"] <= dock["y"]


@pytest.mark.parametrize("ancho", [320, 390, 1366])
def test_el_formulario_muestra_su_accion_principal_y_separa_los_campos(abrir: AbrirPagina, ancho: int) -> None:
    pagina = abrir("/contact", ancho)
    fondo = "e => getComputedStyle(e).backgroundColor"
    principal = pagina.locator("main .c-contact__btn--next")
    # Mismo color que las demás acciones principales: sin fondo parecía una acción secundaria.
    assert principal.evaluate(fondo) == pagina.locator("header .tw\\:btn-primary").evaluate(fondo)
    ayuda = pagina.locator("#contacto-nombre-helper").bounding_box()
    siguiente = pagina.locator('label[for="contacto-empresa"]').bounding_box()
    assert ayuda is not None
    assert siguiente is not None
    assert siguiente["y"] - (ayuda["y"] + ayuda["height"]) >= 12
    # Los tres pasos entran en una fila y sin recortar su nombre.
    pasos = pagina.locator(".c-contact__stepper-item")
    assert len({round(p.evaluate("e => e.getBoundingClientRect().top")) for p in pasos.all()}) == 1
    recortados = "es => es.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)"
    assert pagina.locator(".c-contact__stepper-label").evaluate_all(recortados) == []


@pytest.mark.parametrize("ancho", [390, 1366])
def test_los_titulos_de_la_home_parecen_titulos(abrir: AbrirPagina, ancho: int) -> None:
    """Más grandes que el texto común y más chicos que el H1. Antes se veían como texto de 16 px (#283)."""
    pagina = abrir("/", ancho)
    tamano = "e => parseFloat(getComputedStyle(e).fontSize)"
    h1 = pagina.locator("h1").evaluate(tamano)
    secciones = pagina.locator("h2.c-home-section-title").evaluate_all(f"es => es.map({tamano})")
    assert len(secciones) >= 5
    assert all(16 * 1.5 < s < h1 for s in secciones), (h1, secciones)
