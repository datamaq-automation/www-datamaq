"""add_lead_submissions

Revision ID: a7d3e9f1c2b8
Revises: f5c8b2d9a3e6
Create Date: 2026-11-23 00:00:00.000000

Tabla lead_submissions: claves de envío ya procesadas. Deduplica los reintentos del
formulario (decisión 2026-11-23): la clave UNIQUE se inserta en la misma transacción
que el lead y su fila de outbox, así que un reintento tras éxito no vuelve a notificar.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7d3e9f1c2b8"
down_revision: str | Sequence[str] | None = "f5c8b2d9a3e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "lead_submissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("submission_key", sa.String(length=36), nullable=False),
        sa.Column("lead_id", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("submission_key", name="uq_lead_submissions_key"),
    )
    op.create_index("ix_lead_submissions_created_at", "lead_submissions", ["created_at"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_lead_submissions_created_at", table_name="lead_submissions")
    op.drop_table("lead_submissions")
