"""add_gbraid_wbraid

Revision ID: b8e4f2a6c1d9
Revises: a7d3e9f1c2b8
Create Date: 2026-11-28 00:00:00.000000

Columnas gbraid y wbraid en leads (#115). Antes el sitio guardaba gbraid y wbraid
(clics de iOS sin cookies de terceros) en la columna gclid. La importación de conversiones
offline de Google Ads los recibe en campos distintos, y un gbraid cargado como gclid se
rechaza.

Se aplica en www-dev con el deploy de DevOps. En producción se aplica con el release, que
decide el dueño, ANTES de reiniciar la app: el INSERT ya incluye las columnas, y /ready
devuelve 503 si faltan.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b8e4f2a6c1d9"
down_revision: str | Sequence[str] | None = "a7d3e9f1c2b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("leads", sa.Column("gbraid", sa.String(length=255), nullable=True))
    op.add_column("leads", sa.Column("wbraid", sa.String(length=255), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("leads", "wbraid")
    op.drop_column("leads", "gbraid")
