"""add_precios_venta

Revision ID: d1a7c4e9b3f6
Revises: c9f1a3d7e2b5
Create Date: 2026-12-23 00:00:00.000000

Precios de venta de la web (#317). Nace vacía: sin filas, todo responde «A cotizar». El downgrade borra
la tabla con lo que tenga; antes de correrlo con precios cargados, exportarla.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d1a7c4e9b3f6"
down_revision: str | Sequence[str] | None = "c9f1a3d7e2b5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "precios_venta",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("codigo", sa.String(60), nullable=False),
        sa.Column("descripcion", sa.String(255), nullable=False),
        sa.Column("unidad", sa.String(40), nullable=False),
        sa.Column("importe", sa.Numeric(14, 2), nullable=False),
        sa.Column("vigente_desde", sa.Date(), nullable=False),
        sa.Column("vigente_hasta", sa.Date(), nullable=True),
        sa.Column("publicable", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("autor", sa.String(80), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_precios_venta_codigo_desde", "precios_venta", ["codigo", "vigente_desde"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_precios_venta_codigo_desde", table_name="precios_venta")
    op.drop_table("precios_venta")
