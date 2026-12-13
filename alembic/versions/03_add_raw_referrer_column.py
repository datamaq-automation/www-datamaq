"""add_raw_referrer_column

Revision ID: faf3ac79eb39
Revises: b2c4a1f9d7e3
Create Date: 2026-09-03 00:00:00.000000

Añade la columna raw_referrer (solo auditoría, sin clasificar) a la tabla leads,
para medir cuánto se desvía la atribución cacheada de 30 días del referrer real
antes de decidir si conviene escribir una regla de clasificación nueva.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "faf3ac79eb39"
down_revision: str | Sequence[str] | None = "b2c4a1f9d7e3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("leads", sa.Column("raw_referrer", sa.String(length=500), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("leads", "raw_referrer")
