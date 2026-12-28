"""src/infrastructure/persistence/models/precios.py — Tabla de precios de venta (#317)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, Index, Integer, Numeric, String, false, func
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.persistence.models.leads import Base


class PrecioVentaModel(Base):
    """Solo se agregan filas. Entre dos con la misma vigencia rige la última cargada (id mayor)."""

    __tablename__ = "precios_venta"
    __table_args__ = (Index("ix_precios_venta_codigo_desde", "codigo", "vigente_desde"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo: Mapped[str] = mapped_column(String(60), nullable=False)
    descripcion: Mapped[str] = mapped_column(String(255), nullable=False)
    unidad: Mapped[str] = mapped_column(String(40), nullable=False)
    importe: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    vigente_desde: Mapped[date] = mapped_column(Date, nullable=False)
    vigente_hasta: Mapped[date] = mapped_column(Date, nullable=True)
    publicable: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    autor: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
