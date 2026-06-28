"""create devices and measurements tables

Revision ID: 20260628_0001
Revises:
Create Date: 2026-06-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260628_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "devices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("device_id", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=True),
        sa.Column("nominal_voltage", sa.SmallInteger(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "nominal_voltage = 220",
            name=op.f("ck_devices_nominal_voltage_supported"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_devices")),
    )
    op.create_index(
        op.f("ix_devices_device_id"),
        "devices",
        ["device_id"],
        unique=True,
    )

    op.create_table(
        "measurements",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("device_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("voltage_rms", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("current_rms", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("frequency_hz", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("phase_angle_deg", sa.Numeric(precision=7, scale=3), nullable=False),
        sa.Column("power_factor", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column(
            "apparent_power_va",
            sa.Numeric(precision=16, scale=4),
            nullable=False,
        ),
        sa.Column("active_power_w", sa.Numeric(precision=16, scale=4), nullable=False),
        sa.Column("voltage_status", sa.String(length=20), nullable=False),
        sa.Column("frequency_status", sa.String(length=20), nullable=False),
        sa.Column(
            "anomaly_status",
            sa.String(length=30),
            server_default=sa.text("'not_evaluated'"),
            nullable=False,
        ),
        sa.Column("firmware_version", sa.String(length=50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "current_rms >= 0",
            name=op.f("ck_measurements_current_rms_non_negative"),
        ),
        sa.CheckConstraint(
            "frequency_hz > 0",
            name=op.f("ck_measurements_frequency_hz_positive"),
        ),
        sa.CheckConstraint(
            "phase_angle_deg >= -180 AND phase_angle_deg <= 180",
            name=op.f("ck_measurements_phase_angle_range"),
        ),
        sa.CheckConstraint(
            "power_factor >= 0 AND power_factor <= 1",
            name=op.f("ck_measurements_power_factor_range"),
        ),
        sa.CheckConstraint(
            "sequence >= 0",
            name=op.f("ck_measurements_sequence_non_negative"),
        ),
        sa.CheckConstraint(
            "voltage_rms >= 0",
            name=op.f("ck_measurements_voltage_rms_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.id"],
            name=op.f("fk_measurements_device_id_devices"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_measurements")),
        sa.UniqueConstraint(
            "device_id",
            "sequence",
            name="uq_measurements_device_sequence",
        ),
    )
    op.create_index(
        op.f("ix_measurements_device_id"),
        "measurements",
        ["device_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_measurements_measured_at"),
        "measurements",
        ["measured_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_measurements_measured_at"), table_name="measurements")
    op.drop_index(op.f("ix_measurements_device_id"), table_name="measurements")
    op.drop_table("measurements")
    op.drop_index(op.f("ix_devices_device_id"), table_name="devices")
    op.drop_table("devices")
