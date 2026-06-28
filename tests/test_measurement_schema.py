from datetime import datetime

import pytest
from pydantic import ValidationError

from app.schemas.measurement import MeasurementCreate


def test_measurement_requires_timezone() -> None:
    with pytest.raises(ValidationError):
        MeasurementCreate(
            device_id="ESP32-001",
            sequence=1,
            measured_at=datetime(2026, 6, 28, 10, 30),
            voltage_rms=220,
            current_rms=2,
            frequency_hz=60,
            phase_angle_deg=10,
        )
