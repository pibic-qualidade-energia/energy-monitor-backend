import pytest

from app.schemas.measurement import FrequencyStatus, VoltageStatus
from app.services.electrical_metrics import ElectricalMetricsService


def test_calculate_electrical_metrics() -> None:
    result = ElectricalMetricsService.calculate(
        voltage_rms=221.7,
        current_rms=2.35,
        frequency_hz=60.02,
        phase_angle_deg=18.4,
        nominal_voltage=220,
    )

    assert result.power_factor == pytest.approx(0.948877, abs=0.000001)
    assert result.apparent_power_va == pytest.approx(520.995)
    assert result.active_power_w == pytest.approx(494.3597, abs=0.0001)
    assert result.voltage_status == VoltageStatus.ADEQUATE
    assert result.frequency_status == FrequencyStatus.ADEQUATE


@pytest.mark.parametrize(
    ("voltage", "expected"),
    [
        (220.0, VoltageStatus.ADEQUATE),
        (202.0, VoltageStatus.ADEQUATE),
        (231.0, VoltageStatus.ADEQUATE),
        (201.9, VoltageStatus.PRECARIOUS),
        (232.0, VoltageStatus.PRECARIOUS),
        (190.9, VoltageStatus.CRITICAL),
        (233.1, VoltageStatus.CRITICAL),
    ],
)
def test_classify_voltage_220(voltage: float, expected: VoltageStatus) -> None:
    assert ElectricalMetricsService.classify_voltage_220(voltage) == expected


@pytest.mark.parametrize(
    ("frequency", "expected"),
    [
        (59.9, FrequencyStatus.ADEQUATE),
        (60.0, FrequencyStatus.ADEQUATE),
        (60.1, FrequencyStatus.ADEQUATE),
        (59.89, FrequencyStatus.OUT_OF_RANGE),
        (60.11, FrequencyStatus.OUT_OF_RANGE),
    ],
)
def test_classify_frequency(frequency: float, expected: FrequencyStatus) -> None:
    assert ElectricalMetricsService.classify_frequency(frequency) == expected
