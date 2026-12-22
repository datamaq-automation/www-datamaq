"""Gateway YAML de tarifas vigentes leídas desde data/content/planes.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import yaml

from src.domain.asistente.ports import TarifasGateway
from src.domain.asistente.value_objects import CatalogoDataMaq, TarifaPlan


class TarifasYamlGateway(TarifasGateway):
    """Lee planes y precios aprobados desde data/content/planes.yaml."""

    def __init__(self, ruta_planes: Path) -> None:
        self._ruta = ruta_planes

    def catalogo(self) -> CatalogoDataMaq:
        """Devuelve el catálogo oficial sin hardcodear precios."""
        if not self._ruta.exists():
            return CatalogoDataMaq()
        datos: Any = yaml.safe_load(self._ruta.read_text(encoding="utf-8"))
        if not isinstance(datos, dict):
            return CatalogoDataMaq()
        datos_map = cast(dict[str, Any], datos)
        planes_raw = datos_map.get("planes")
        if not isinstance(planes_raw, list):
            return CatalogoDataMaq()
        planes: list[TarifaPlan] = []
        for item_raw in cast(list[Any], planes_raw):
            if not isinstance(item_raw, dict):
                continue
            item = cast(dict[str, Any], item_raw)
            id_ = str(item.get("id", "")).strip()
            nombre = str(item.get("name", "")).strip()
            precio = str(item.get("price", "A cotizar")).strip() or "A cotizar"
            if id_:
                planes.append(TarifaPlan(id=id_, nombre=nombre, precio=precio))
        return CatalogoDataMaq(planes=tuple(planes))
