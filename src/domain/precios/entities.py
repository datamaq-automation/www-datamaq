"""src/domain/precios/entities.py — Precio de venta con vigencia. Nunca costos ni márgenes (#317)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

A_COTIZAR = "A cotizar"


class PrecioInvalidoError(ValueError):
    """El precio no cumple las reglas de la lista."""


@dataclass(frozen=True)
class PrecioVenta:
    """Precio de un ítem desde una fecha. No se modifica: una lista nueva agrega otro con su vigencia."""

    codigo: str
    descripcion: str
    unidad: str
    importe: Decimal
    vigente_desde: date
    autor: str
    vigente_hasta: date | None = None
    publicable: bool = False
    """Si se puede mostrar en una página o decir en el chat. Lo decide el dueño (#290)."""

    def __post_init__(self) -> None:
        for campo in ("codigo", "descripcion", "unidad", "autor"):
            if not getattr(self, campo).strip():
                raise PrecioInvalidoError(f"falta {campo}")
        if not self.importe.is_finite() or self.importe <= 0:
            raise PrecioInvalidoError("el importe tiene que ser mayor que cero")
        if self.importe != self.importe.quantize(Decimal("0.01")):
            raise PrecioInvalidoError("el importe lleva como máximo dos decimales")
        if self.vigente_hasta is not None and self.vigente_hasta < self.vigente_desde:
            raise PrecioInvalidoError("vigente_hasta es anterior a vigente_desde")

    def rige_en(self, fecha: date) -> bool:
        return self.vigente_desde <= fecha and (self.vigente_hasta is None or fecha <= self.vigente_hasta)


@dataclass(frozen=True)
class RespuestaPrecio:
    """Lo que se le puede decir a quien pregunta. Sin `precio`, el texto es «A cotizar»."""

    texto: str
    precio: PrecioVenta | None = None
