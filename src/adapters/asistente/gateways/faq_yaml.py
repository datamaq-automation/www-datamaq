"""src/adapters/asistente/gateways/faq_yaml.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import yaml

from src.domain.asistente.services.dialogo import IndiceFaq
from src.domain.asistente.value_objects import PreguntaFrecuente


def _cargar_yaml(ruta: Path) -> dict[str, object]:
    if not ruta.exists():
        return {}
    datos: object = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    if isinstance(datos, dict):
        return cast(dict[str, object], datos)
    return {}


def cargar_textos(ruta: Path) -> dict[str, str]:
    """Lee data/asistente/texts.yaml devolviendo un mapa clave -> texto."""
    crudo = _cargar_yaml(ruta)
    return {str(k): str(v) for k, v in crudo.items() if isinstance(v, str)}


def cargar_faq(ruta: Path) -> IndiceFaq | None:
    """Construye el IndiceFaq desde data/asistente/faq.yaml."""
    crudo = _cargar_yaml(ruta)
    preguntas_raw = crudo.get("preguntas")
    if not isinstance(preguntas_raw, list) or not preguntas_raw:
        return None
    umbral_raw = crudo.get("umbral", 0.35)
    umbral = float(umbral_raw) if isinstance(umbral_raw, (int, float)) else 0.35
    preguntas: list[PreguntaFrecuente] = []
    for item_raw in cast(list[object], preguntas_raw):
        if not isinstance(item_raw, dict):
            continue
        item = cast(dict[str, object], item_raw)
        id_ = str(item.get("id", "")).strip()
        formas_raw = item.get("formas", [])
        if not id_ or not isinstance(formas_raw, list):
            continue
        formas = tuple(str(f).strip() for f in cast(list[object], formas_raw) if str(f).strip())
        if formas:
            preguntas.append(PreguntaFrecuente(id=id_, formas=formas))
    if not preguntas:
        return None
    return IndiceFaq(preguntas=preguntas, umbral=umbral)


def cargar_intenciones(ruta: Path) -> list[tuple[str, str]]:
    """Lee pares (texto, etiqueta) desde data/asistente/intenciones.yaml."""
    crudo = _cargar_yaml(ruta)
    mapa = crudo.get("intenciones")
    if not isinstance(mapa, dict):
        return []
    ejemplos: list[tuple[str, str]] = []
    for etiqueta, frases in cast(dict[Any, Any], mapa).items():
        if not isinstance(frases, list):
            continue
        for frase in cast(list[object], frases):
            texto = str(frase).strip()
            if texto:
                ejemplos.append((texto, str(etiqueta).strip()))
    return ejemplos
