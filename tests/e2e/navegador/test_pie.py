"""tests/e2e/navegador/test_pie.py — El pie se lee como una sola pieza alineada."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from tests.e2e.navegador.conftest import AbrirPagina

ARRIBA = "es => es.map((e) => Math.round(e.getBoundingClientRect().top))"
LETRA = "es => [...new Set(es.map((e) => getComputedStyle(e).fontSize))]"


@pytest.mark.parametrize("ancho", [1024, 1366])
def test_los_grupos_comparten_fila_y_altura(abrir: AbrirPagina, ancho: int) -> None:
    """Eran cuatro grupos en tres columnas: el último caía solo y cada título arrancaba a otra altura."""
    titulos = abrir("/", ancho).locator(".c-home-footer__nav-title").evaluate_all(ARRIBA)
    assert len(titulos) == 4
    assert max(titulos) - min(titulos) <= 1


@pytest.mark.parametrize("ancho", [390, 1366])
def test_los_enlaces_del_mismo_nivel_miden_igual(abrir: AbrirPagina, ancho: int) -> None:
    pagina = abrir("/", ancho)
    assert len(pagina.locator(".c-home-footer__links-container a").evaluate_all(LETRA)) == 1
    legales = pagina.locator(".c-home-footer__lower-links :is(a, button)")
    assert legales.count() == 4
    assert len(legales.evaluate_all(LETRA)) == 1


def test_los_enlaces_legales_arrancan_a_la_izquierda(abrir: AbrirPagina) -> None:
    """A la derecha quedaban debajo del botón flotante."""
    pagina = abrir("/", 1366)
    marca = pagina.locator(".c-home-footer__brand").bounding_box()
    primero = pagina.locator(".c-home-footer__lower-links a").first.bounding_box()
    assert marca is not None
    assert primero is not None
    assert abs(marca["x"] - primero["x"]) <= 1


def test_los_nombres_de_industria_se_entienden_solos(abrir: AbrirPagina) -> None:
    """«Industria de Cables» quedaba como «de Cables»."""
    nombres = abrir("/", 1366).locator('.c-home-footer a[href^="/industria/"]').all_inner_texts()
    assert "Cables" in nombres
    assert not [n for n in nombres if n[:1].islower()]
