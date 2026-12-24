"""tests/e2e/navegador/test_menu.py — Navegación en celular con el dedo y con teclado (#278)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.navegador.conftest import AbrirPagina

ENLACES = "header nav a"


def _menu(pagina: Page) -> tuple:
    return pagina.get_by_role("button", name="Menú"), pagina.locator("#menu-principal")


@pytest.mark.parametrize("ancho", [320, 390, 800])
@pytest.mark.parametrize("ruta", ["/", "/contact", "/cursos/entende-tu-factura-energia"])
def test_en_celular_el_menu_llega_a_todos_los_enlaces(abrir: AbrirPagina, ruta: str, ancho: int) -> None:
    pagina = abrir(ruta, ancho)
    boton, menu = _menu(pagina)
    expect(menu).to_be_hidden()
    expect(boton).to_have_attribute("aria-expanded", "false")
    expect(boton).to_have_attribute("aria-controls", "menu-principal")

    boton.click()
    expect(boton).to_have_attribute("aria-expanded", "true")
    enlaces = pagina.locator(ENLACES)
    assert enlaces.count() >= 4
    alto = pagina.viewport_size["height"] if pagina.viewport_size else 0
    for enlace in enlaces.all():
        expect(enlace).to_be_visible()
        caja = enlace.bounding_box()
        assert caja is not None
        assert caja["height"] >= 44
        assert caja["y"] + caja["height"] <= alto
    expect(pagina.locator(".c-flotantes")).to_be_hidden()

    boton.click()
    expect(menu).to_be_hidden()


def test_con_teclado_se_abre_se_recorre_y_escape_devuelve_el_foco(abrir: AbrirPagina) -> None:
    pagina = abrir("/", 390)
    boton, menu = _menu(pagina)
    boton.focus()
    pagina.keyboard.press("Enter")
    expect(menu).to_be_visible()
    pagina.keyboard.press("Tab")
    expect(pagina.locator(ENLACES).first).to_be_focused()
    pagina.keyboard.press("Escape")
    expect(menu).to_be_hidden()
    expect(boton).to_be_focused()


def test_elegir_un_ancla_de_la_misma_pagina_cierra_el_menu(abrir: AbrirPagina) -> None:
    pagina = abrir("/", 390)
    boton, menu = _menu(pagina)
    boton.click()
    pagina.locator('header nav a[href="#faq"]').click()
    expect(menu).to_be_hidden()
    assert pagina.url.endswith("#faq")


def test_salir_del_menu_con_tab_lo_cierra(abrir: AbrirPagina) -> None:
    pagina = abrir("/", 390)
    boton, menu = _menu(pagina)
    boton.click()
    pagina.locator(ENLACES).last.focus()
    pagina.keyboard.press("Tab")
    expect(menu).to_be_hidden()


@pytest.mark.parametrize("ancho", [390, 1366])
def test_el_encabezado_tiene_un_solo_acceso_a_contacto_fuera_del_menu(abrir: AbrirPagina, ancho: int) -> None:
    accesos = abrir("/", ancho).locator('header a[href="/contact"]:visible').all()
    fuera = [a for a in accesos if not a.evaluate("e => !!e.closest('nav')")]
    assert len(fuera) == 1


def test_en_escritorio_no_hay_boton_de_menu(abrir: AbrirPagina) -> None:
    boton, menu = _menu(abrir("/", 1366))
    expect(boton).to_have_count(0)  # oculto: tampoco está en el árbol de accesibilidad
    expect(menu).to_be_visible()


def test_roto_a_proposito() -> None:
    raise AssertionError("roto a propósito")
