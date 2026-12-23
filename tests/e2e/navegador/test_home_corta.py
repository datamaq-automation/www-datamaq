"""tests/e2e/navegador/test_home_corta.py — La home resume y deriva a las páginas que ya tienen el detalle (#279)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from playwright.sync_api import Page

from tests.e2e.navegador.conftest import AbrirPagina

VER_TODO = "* { content-visibility: visible !important; }"


def _pantallas(pagina: Page) -> float:
    pagina.add_style_tag(content=VER_TODO)
    return float(pagina.evaluate("document.documentElement.scrollHeight / innerHeight"))


def test_la_home_en_celular_no_pasa_de_dieciseis_pantallas(abrir: AbrirPagina) -> None:
    """Medía 26,6: quien buscaba contacto tenía que pasar por todo el catálogo."""
    assert _pantallas(abrir("/", 390)) <= 16


def test_guias_y_cursos_muestran_tres_y_enlazan_al_listado(abrir: AbrirPagina) -> None:
    pagina = abrir("/", 390)
    for seccion in ("guias", "cursos"):
        assert pagina.locator(f"#{seccion} article").count() == 3
        assert pagina.locator(f'#{seccion} a[href="/{seccion}"]').is_visible()


def test_ningun_beneficio_del_encabezado_se_repite(abrir: AbrirPagina) -> None:
    textos = abrir("/", 390).locator(".c-home-hero li, .c-home-hero__trust-chip").all_inner_texts()
    finales = [t.split(": ", 1)[-1] for t in textos]
    assert len(finales) == 3
    assert len(set(finales)) == len(finales)


def test_el_detalle_del_servicio_se_abre_con_teclado(abrir: AbrirPagina) -> None:
    """El detalle queda plegado, no borrado, y el botón de consulta sigue a la vista."""
    tarjeta = abrir("/", 390).locator("#servicios .c-home-service-card").first
    lista = tarjeta.locator(".c-home-service-card__list")
    assert not lista.is_visible()
    assert tarjeta.locator(".c-home-service-card__cta").is_visible()
    tarjeta.locator("summary").press("Enter")
    assert lista.is_visible()


def test_las_preguntas_restantes_siguen_en_la_pagina(abrir: AbrirPagina) -> None:
    pagina = abrir("/", 390)
    preguntas = pagina.locator("#faq .c-home-faq__item")
    total = preguntas.count()
    assert total > 5
    assert preguntas.nth(4).is_visible()
    assert preguntas.nth(5).is_hidden()
    pagina.locator("#faq .c-home-mas > summary").click()
    assert preguntas.nth(total - 1).is_visible()
