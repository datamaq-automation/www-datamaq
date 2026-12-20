"""add_lead_retention

Revision ID: c9f1a3d7e2b5
Revises: b8e4f2a6c1d9
Create Date: 2026-12-20 00:00:00.000000

Conservación de las consultas (decisión 2026-12-20, repo padre): converted_at marca la consulta que
pasó a trabajo (se conserva 10 años; sin marca, 24 meses desde el último contacto) y anonymized_at
registra cuándo se anonimizó, para que la tarea sea idempotente. Ambas son NULL: ninguna consulta
existente queda como convertida ni anonimizada. El INSERT de leads no las usa, así que aplicar esta
migración antes o después del release no afecta a /ready.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c9f1a3d7e2b5"
down_revision: str | Sequence[str] | None = "b8e4f2a6c1d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("leads", sa.Column("converted_at", sa.DateTime(), nullable=True))
    op.add_column("leads", sa.Column("anonymized_at", sa.DateTime(), nullable=True))
    op.create_index("ix_leads_retencion", "leads", ["anonymized_at", "created_at"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_leads_retencion", table_name="leads")
    op.drop_column("leads", "anonymized_at")
    op.drop_column("leads", "converted_at")
