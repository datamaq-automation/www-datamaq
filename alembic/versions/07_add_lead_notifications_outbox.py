"""add_lead_notifications_outbox

Revision ID: f5c8b2d9a3e6
Revises: e4b7a1c8f2d5
Create Date: 2026-11-21 00:00:00.000000

Implementa la tabla lead_notifications_outbox para el patrón Transactional Outbox
conforme a la norma ISO 9001:2015 (§8.2.3), garantizando resiliencia y auditoría
de entrega para alertas críticas a Telegram Bot y SMTP.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f5c8b2d9a3e6"
down_revision: str | Sequence[str] | None = "e4b7a1c8f2d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "lead_notifications_outbox",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lead_id", sa.String(length=40), nullable=False),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_outbox_status_created", "lead_notifications_outbox", ["status", "created_at"])
    op.create_index("ix_outbox_lead_id", "lead_notifications_outbox", ["lead_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_outbox_lead_id", table_name="lead_notifications_outbox")
    op.drop_index("ix_outbox_status_created", table_name="lead_notifications_outbox")
    op.drop_table("lead_notifications_outbox")
