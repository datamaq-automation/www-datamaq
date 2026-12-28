"""tests/unit/test_plantillas_estrictas.py — Una variable que falta corta la generación; no se publica un hueco."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from pathlib import Path
from typing import Any

import pytest
from jinja2 import StrictUndefined, UndefinedError

from src.adapters.content.presenters.presentador import present_contenido
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.plantillas.ctx_editorial import contexto_detalle_guia, contexto_listado_guias
from src.infrastructure.plantillas.motor import obtener_entorno, renderizar

COMPONENTES = sorted(p.stem for p in Path("templates/sitio/partials/components").glob("*.html"))


def test_el_motor_corta_ante_una_variable_que_falta():
    entorno = obtener_entorno()
    assert entorno.undefined is StrictUndefined
    with pytest.raises(UndefinedError):
        entorno.from_string("{{ no_existe }}").render()


def _paginas_de_guias() -> list[tuple[str, dict[str, Any]]]:
    servicio = crear_data_service()
    contenido = servicio.get_contenido()
    guia = servicio.get_guias()[0].slug
    return [contexto_listado_guias(contenido, servicio), contexto_detalle_guia(contenido, servicio, guia)]


@pytest.mark.parametrize("indice", [0, 1], ids=["listado", "detalle"])
def test_las_guias_llevan_barra_inferior_y_texto_legal(indice: int):
    plantilla, contexto = _paginas_de_guias()[indice]
    html = renderizar(plantilla, contexto)
    assert html.count('class="c-home-dock__link') == 4
    legal = re.search(r'<p class="c-home-footer__legal">(.*?)</p>', html)
    assert legal and legal.group(1).strip()


@pytest.mark.parametrize("componente", COMPONENTES)
def test_la_vista_previa_dibuja_cada_componente(componente: str):
    presentado = present_contenido(crear_data_service().get_contenido())
    contexto: dict[str, Any] = {
        "brand": presentado["brand"],
        "content": presentado["content"],
        "seo": presentado["seo"],
        "footer": presentado["footer"],
        "partial_name": componente,
        "planes": crear_data_service().get_planes(),
    }
    assert "</html>" in renderizar("preview.html", contexto)
