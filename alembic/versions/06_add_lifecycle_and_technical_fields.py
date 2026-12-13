"""add_lifecycle_and_technical_fields

Revision ID: e4b7a1c8f2d5
Revises: c3a9d2e7f1b4
Create Date: 2026-11-21 00:00:00.000000

Incorpora columnas para requisitos técnicos de cotización (distribuidora, potencia_kw,
servicio_interes), granularidad de marketing (utm_term, utm_content) y ciclo de vida
del lead (status, contacted_at, quoted_at, closed_at, rejection_reason) según ISO 9001:2015 (§8.2 y §9.1.3).
Crea índices optimizados para auditoría de estados y reporte de campañas.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e4b7a1c8f2d5"
down_revision: str | Sequence[str] | None = "c3a9d2e7f1b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("leads", sa.Column("distribuidora", sa.String(length=50), nullable=True))
    op.add_column("leads", sa.Column("potencia_kw", sa.String(length=50), nullable=True))
    op.add_column("leads", sa.Column("servicio_interes", sa.String(length=80), nullable=True))
    op.add_column("leads", sa.Column("utm_term", sa.String(length=255), nullable=True))
    op.add_column("leads", sa.Column("utm_content", sa.String(length=255), nullable=True))
    op.add_column("leads", sa.Column("status", sa.String(length=20), server_default="nuevo", nullable=False))
    op.add_column("leads", sa.Column("contacted_at", sa.DateTime(), nullable=True))
    op.add_column("leads", sa.Column("quoted_at", sa.DateTime(), nullable=True))
    op.add_column("leads", sa.Column("closed_at", sa.DateTime(), nullable=True))
    op.add_column("leads", sa.Column("rejection_reason", sa.Text(), nullable=True))

    op.create_index("ix_leads_created_status", "leads", ["created_at", "status"])
    op.create_index("ix_leads_campaign", "leads", ["utm_campaign", "created_at"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_leads_campaign", table_name="leads")
    op.drop_index("ix_leads_created_status", table_name="leads")

    op.drop_column("leads", "rejection_reason")
    op.drop_column("leads", "closed_at")
    op.drop_column("leads", "quoted_at")
    op.drop_column("leads", "contacted_at")
    op.drop_column("leads", "status")
    op.drop_column("leads", "utm_content")
    op.drop_column("leads", "utm_term")
    op.drop_column("leads", "servicio_interes")
    op.drop_column("leads", "potencia_kw")
    op.drop_column("leads", "distribuidora")
