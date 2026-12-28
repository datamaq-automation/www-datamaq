"""tests/unit/test_titulos_de_lecciones.py — Los títulos de una lección siguen al H1 de la página sin saltos (#280)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re

import pytest

from src.adapters.content.gateways.markdown_html import MarkdownHtmlGateway


@pytest.mark.parametrize(
    ("texto", "niveles"),
    [
        ("### A\n\n#### B\n\n### C", ["2", "3", "2"]),
        ("## A\n\n### B", ["2", "3"]),
        ("# A\n\n### B", ["2", "3"]),
        ("Sin títulos", []),
    ],
)
def test_los_titulos_empiezan_en_h2_y_no_saltan(texto: str, niveles: list[str]) -> None:
    html = MarkdownHtmlGateway().to_html(texto, titulos_desde=2)
    assert re.findall(r"<h(\d)>", html) == niveles
    assert re.findall(r"</h(\d)>", html) == niveles


def test_sin_pedirlo_los_niveles_no_cambian() -> None:
    assert MarkdownHtmlGateway().to_html("### A") == "<h3>A</h3>"


def test_la_esquina_vacia_de_una_tabla_no_es_un_encabezado() -> None:
    html = MarkdownHtmlGateway().to_html("| | A |\n|---|---|\n| B | 1 |")
    assert "<th></th>" not in html
    assert "<th>A</th>" in html
