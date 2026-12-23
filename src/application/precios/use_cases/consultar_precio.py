"""src/application/precios/use_cases/consultar_precio.py — Única forma de saber el precio vigente de un ítem."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import date
from decimal import Decimal

from src.domain.precios.entities import A_COTIZAR, RespuestaPrecio
from src.domain.precios.ports import PreciosRepository


def formatear_importe(importe: Decimal) -> str:
    """Pesos con punto de miles y coma decimal; los centavos solo si los hay."""
    texto = f"{importe:,.2f}".removesuffix(".00")
    return "$" + texto.translate(str.maketrans(",.", ".,"))


class ConsultarPrecio:
    """Sin precio vigente responde «A cotizar»: no hay valor de respaldo."""

    def __init__(self, precios: PreciosRepository) -> None:
        self._precios = precios

    async def ejecutar(self, codigo: str, fecha: date, *, uso_interno: bool = False) -> RespuestaPrecio:
        """Un ítem no publicable solo se ve con `uso_interno`, que las páginas y el chat no usan."""
        precio = await self._precios.ultimo(codigo, fecha)
        if precio is None or not precio.rige_en(fecha) or not (precio.publicable or uso_interno):
            return RespuestaPrecio(A_COTIZAR)
        return RespuestaPrecio(f"{formatear_importe(precio.importe)} por {precio.unidad}", precio)
