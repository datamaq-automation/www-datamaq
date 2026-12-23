"""src/infrastructure/persistence/repositories/precios_repository.py — Lista de precios en la base de la web."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from collections.abc import Sequence
from dataclasses import asdict
from datetime import date

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncEngine

from src.domain.precios.entities import PrecioVenta
from src.domain.precios.ports import PreciosRepository
from src.infrastructure.persistence.models.precios import PrecioVentaModel


class PreciosRepositorySQL(PreciosRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def ultimo(self, codigo: str, fecha: date) -> PrecioVenta | None:
        m = PrecioVentaModel
        consulta = (
            select(
                m.codigo, m.descripcion, m.unidad, m.importe, m.vigente_desde, m.autor, m.vigente_hasta, m.publicable
            )
            .where(m.codigo == codigo, m.vigente_desde <= fecha)
            .order_by(m.vigente_desde.desc(), m.id.desc())
            .limit(1)
        )
        async with self._engine.connect() as conexion:
            fila = (await conexion.execute(consulta)).mappings().first()
        return PrecioVenta(**fila) if fila else None

    async def agregar(self, precios: Sequence[PrecioVenta]) -> None:
        async with self._engine.begin() as conexion:
            await conexion.execute(insert(PrecioVentaModel), [asdict(precio) for precio in precios])
