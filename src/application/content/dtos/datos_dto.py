"""src/application/content/dtos/datos_dto.py — Forma de los archivos de data/ que se usan sin convertir a un modelo."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import TypedDict

Localidades = dict[str, dict[str, dict[str, str]]]
"""Provincia → municipio → localidad → nombre para mostrar."""


class Geografia(TypedDict):
    """data/meta/geografia.yaml. `nombres` va por tipo: provincias y municipios."""

    localidades: Localidades
    nombres: dict[str, dict[str, str]]


class Reemplazo(TypedDict):
    buscar: str
    reemplazar: str


class CanalContacto(TypedDict):
    """data/config/canal_contacto.yaml."""

    texto_cta: str
    texto_error_envio: str
    lineas_por_pagina: dict[str, str]
    panel: dict[str, str]
    paginas: list[Reemplazo]
    llms: list[Reemplazo]
