"""add_lead_source_if_missing

Revision ID: c3a9d2e7f1b4
Revises: 8f6e2c1a3d5b
Create Date: 2026-10-10 00:00:00.000000

Cierra el drift entre models.py y la cadena 01→04: la columna lead_source (VARCHAR(80), NULL)
está en el modelo y en producción, pero ninguna migración la creaba. Una base armada solo con
alembic no la tenía y el guardado de leads fallaba.

Es idempotente: si la columna ya existe (producción, donde se agregó a mano antes de la cadena
de alembic), no hace nada. Ver docs/remediacion-leads-migraciones.md y specs/migracion-05-drift-leads.md.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c3a9d2e7f1b4"
down_revision: str | Sequence[str] | None = "8f6e2c1a3d5b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Agrega lead_source solo si falta."""
    columnas = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("leads")}
    if "lead_source" not in columnas:
        op.add_column("leads", sa.Column("lead_source", sa.String(length=80), nullable=True))


def downgrade() -> None:
    """No-op a propósito: lead_source puede existir antes de esta revisión (producción). Borrarla perdería datos."""
