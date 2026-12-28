"""add_chat_esperas

Revision ID: e2b8d5f0c4a7
Revises: d1a7c4e9b3f6
Create Date: 2026-12-27 00:00:00.000000

Conversaciones del chat en las que el robot espera una respuesta (#353). Sin textos ni datos de la persona:
cada fila se borra al resolverse. El downgrade la borra sin pérdida.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e2b8d5f0c4a7"
down_revision: str | Sequence[str] | None = "d1a7c4e9b3f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "chat_esperas",
        sa.Column("conversacion_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("vence_en", sa.DateTime(), nullable=False),
        sa.Column("tomada_hasta", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("conversacion_id"),
    )
    op.create_index("ix_chat_esperas_vence_en", "chat_esperas", ["vence_en"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_chat_esperas_vence_en", table_name="chat_esperas")
    op.drop_table("chat_esperas")
