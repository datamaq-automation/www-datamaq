"""src/adapters/asistente/gateways/tarifas_yaml.py — Gateway YAML de tarifas vigentes."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from pathlib import Path
from typing import cast

import yaml

from src.domain.asistente.value_objects import CatalogoDataMaq, TarifaPlan


class TarifasYamlGateway:
    """Lee planes y precios aprobados desde data/content/planes.yaml."""

    def __init__(self, ruta_planes: Path) -> None:
        self._ruta = ruta_planes

    def catalogo(self) -> CatalogoDataMaq:
        """Devuelve el catálogo oficial sin hardcodear precios."""
        if not self._ruta.exists():
            return CatalogoDataMaq()
        datos: object = yaml.safe_load(self._ruta.read_text(encoding="utf-8"))
        if not isinstance(datos, dict):
            return CatalogoDataMaq()
        datos_map = cast(dict[str, object], datos)
        planes_raw = datos_map.get("planes")
        if not isinstance(planes_raw, list):
            return CatalogoDataMaq()
        planes: list[TarifaPlan] = []
        for item_raw in cast(list[object], planes_raw):
            if not isinstance(item_raw, dict):
                continue
            item = cast(dict[str, object], item_raw)
            id_ = str(item.get("id", "")).strip()
            nombre = str(item.get("name", "")).strip()
            precio = str(item.get("price", "A cotizar")).strip() or "A cotizar"
            if id_:
                planes.append(TarifaPlan(id=id_, nombre=nombre, precio=precio))
        return CatalogoDataMaq(planes=tuple(planes))
