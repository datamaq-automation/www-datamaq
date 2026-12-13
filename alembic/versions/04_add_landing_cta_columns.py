"""add_landing_cta_columns

Revision ID: 8f6e2c1a3d5b
Revises: faf3ac79eb39
Create Date: 2026-10-07 00:00:00.000000

Añade las columnas landing_slug y cta_element a la tabla leads,
para auditar qué landing y qué posición del CTA (hero, inline) fue clicada.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "8f6e2c1a3d5b"
down_revision: str | Sequence[str] | None = "faf3ac79eb39"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("leads", sa.Column("landing_slug", sa.String(length=100), nullable=True))
    op.add_column("leads", sa.Column("cta_element", sa.String(length=200), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("leads", "cta_element")
    op.drop_column("leads", "landing_slug")
