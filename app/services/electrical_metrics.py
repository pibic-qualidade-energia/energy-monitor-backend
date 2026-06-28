from dataclasses import dataclass
from math import cos, radians

from app.schemas.measurement import FrequencyStatus, VoltageStatus


@dataclass(frozen=True, slots=True)
class ElectricalMetrics:
    power_factor: float
    apparent_power_va: float
    active_power_w: float
    voltage_status: VoltageStatus
    frequency_status: FrequencyStatus


class ElectricalMetricsService:
    """Calcula os indicadores derivados das leituras enviadas pela placa."""

    @staticmethod
    def calculate(
        *,
        voltage_rms: float,
        current_rms: float,
        frequency_hz: float,
        phase_angle_deg: float,
        nominal_voltage: int,
    ) -> ElectricalMetrics:
        if nominal_voltage != 220:
            raise ValueError("A classificação inicial suporta apenas redes nominais de 220 V.")

        power_factor = min(1.0, max(0.0, abs(cos(radians(phase_angle_deg)))))
        apparent_power_va = voltage_rms * current_rms
        active_power_w = apparent_power_va * power_factor

        return ElectricalMetrics(
            power_factor=round(power_factor, 6),
            apparent_power_va=round(apparent_power_va, 4),
            active_power_w=round(active_power_w, 4),
            voltage_status=ElectricalMetricsService.classify_voltage_220(voltage_rms),
            frequency_status=ElectricalMetricsService.classify_frequency(frequency_hz),
        )

    @staticmethod
    def classify_voltage_220(voltage_rms: float) -> VoltageStatus:
        if 202 <= voltage_rms <= 231:
            return VoltageStatus.ADEQUATE
        if 191 <= voltage_rms < 202 or 231 < voltage_rms <= 233:
            return VoltageStatus.PRECARIOUS
        return VoltageStatus.CRITICAL

    @staticmethod
    def classify_frequency(frequency_hz: float) -> FrequencyStatus:
        if 59.9 <= frequency_hz <= 60.1:
            return FrequencyStatus.ADEQUATE
        return FrequencyStatus.OUT_OF_RANGE
