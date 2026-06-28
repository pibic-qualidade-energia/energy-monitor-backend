"""add measurement query index

Revision ID: 20260628_0003
Revises: 20260628_0002
Create Date: 2026-06-28 20:00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260628_0003"
down_revision: str | None = "20260628_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_measurements_device_measured_at",
        "measurements",
        ["device_id", "measured_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_measurements_device_measured_at",
        table_name="measurements",
    )
