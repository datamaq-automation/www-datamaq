"""src/domain/precios/ports.py — Puerto de la lista de precios de venta."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import date

from src.domain.precios.entities import PrecioVenta


class PreciosRepository(ABC):
    @abstractmethod
    async def ultimo(self, codigo: str, fecha: date) -> PrecioVenta | None:
        """El precio cargado más reciente que ya empezó a regir en `fecha`, aunque haya vencido."""

    @abstractmethod
    async def agregar(self, precios: Sequence[PrecioVenta]) -> None:
        """Agrega todos o ninguno. No modifica ni borra los anteriores."""
