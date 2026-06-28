"""add api key fields to devices

Revision ID: 20260628_0002
Revises: 20260628_0001
Create Date: 2026-06-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260628_0002"
down_revision: str | None = "20260628_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "devices",
        sa.Column("api_key_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "devices",
        sa.Column("api_key_prefix", sa.String(length=12), nullable=True),
    )
    op.add_column(
        "devices",
        sa.Column("api_key_created_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("devices", "api_key_created_at")
    op.drop_column("devices", "api_key_prefix")
    op.drop_column("devices", "api_key_hash")
