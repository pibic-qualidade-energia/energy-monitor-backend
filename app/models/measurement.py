from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.device import Device


class Measurement(Base):
    __tablename__ = "measurements"
    __table_args__ = (
        Index(
            "ix_measurements_device_measured_at",
            "device_id",
            "measured_at",
        ),
        UniqueConstraint(
            "device_id",
            "sequence",
            name="uq_measurements_device_sequence",
        ),
        CheckConstraint("sequence >= 0", name="sequence_non_negative"),
        CheckConstraint("voltage_rms >= 0", name="voltage_rms_non_negative"),
        CheckConstraint("current_rms >= 0", name="current_rms_non_negative"),
        CheckConstraint("frequency_hz > 0", name="frequency_hz_positive"),
        CheckConstraint(
            "phase_angle_deg >= -180 AND phase_angle_deg <= 180",
            name="phase_angle_range",
        ),
        CheckConstraint(
            "power_factor >= 0 AND power_factor <= 1",
            name="power_factor_range",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    device_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    measured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    voltage_rms: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    current_rms: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    frequency_hz: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    phase_angle_deg: Mapped[Decimal] = mapped_column(Numeric(7, 3), nullable=False)
    power_factor: Mapped[Decimal] = mapped_column(Numeric(8, 6), nullable=False)
    apparent_power_va: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    active_power_w: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    voltage_status: Mapped[str] = mapped_column(String(20), nullable=False)
    frequency_status: Mapped[str] = mapped_column(String(20), nullable=False)
    anomaly_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="not_evaluated",
        server_default=text("'not_evaluated'"),
    )
    firmware_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    device: Mapped[Device] = relationship(back_populates="measurements")
