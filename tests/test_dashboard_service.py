from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID

from app.services.dashboard import DashboardService

DEVICE_ID = UUID("60d73e04-e45a-49fd-959f-cfc8db68ff21")
START_AT = datetime(2026, 6, 27, 3, 0, tzinfo=UTC)
END_AT = datetime(2026, 6, 28, 3, 0, tzinfo=UTC)


def make_device():  # type: ignore[no-untyped-def]
    return SimpleNamespace(
        id=DEVICE_ID,
        device_id="ESP32-001",
        name="Protótipo principal",
        nominal_voltage=220,
        is_active=True,
    )


def empty_row() -> dict[str, object]:
    row: dict[str, object] = {"total_samples": 0}
    for prefix in (
        "voltage_rms",
        "current_rms",
        "frequency_hz",
        "power_factor",
        "apparent_power_va",
        "active_power_w",
    ):
        row[f"{prefix}_average"] = None
        row[f"{prefix}_minimum"] = None
        row[f"{prefix}_maximum"] = None

    row.update(
        {
            "voltage_adequate_count": None,
            "voltage_precarious_count": None,
            "voltage_critical_count": None,
            "frequency_adequate_count": None,
            "frequency_out_of_range_count": None,
            "anomaly_count": None,
            "normal_count": None,
            "not_evaluated_count": None,
        }
    )
    return row


class FakeDeviceRepository:
    async def get_by_device_id(self, device_id: str):  # type: ignore[no-untyped-def]
        assert device_id == "ESP32-001"
        return make_device()


class FakeMeasurementRepository:
    def __init__(self, *, row: dict[str, object], latest=None) -> None:  # type: ignore[no-untyped-def]
        self.row = row
        self.latest = latest

    async def get_latest_by_device(self, *, device_db_id):  # type: ignore[no-untyped-def]
        assert device_db_id == DEVICE_ID
        return self.latest

    async def summarize_by_period(self, *, device_db_id, start_at, end_at):  # type: ignore[no-untyped-def]
        assert device_db_id == DEVICE_ID
        assert start_at == START_AT
        assert end_at == END_AT
        return self.row


async def test_dashboard_service_handles_period_without_measurements() -> None:
    service = DashboardService(None)  # type: ignore[arg-type]
    service.device_repository = FakeDeviceRepository()  # type: ignore[assignment]
    service.measurement_repository = FakeMeasurementRepository(  # type: ignore[assignment]
        row=empty_row()
    )

    response = await service.get_summary(
        device_id="ESP32-001",
        start_at=START_AT,
        end_at=END_AT,
    )

    assert response.latest_measurement is None
    assert response.indicators.total_samples == 0
    assert response.indicators.voltage_rms.average is None
    assert response.compliance.voltage.adequate.percentage == 0.0
    assert response.anomalies.anomaly_percentage == 0.0
    assert response.anomalies.evaluation_coverage_percentage == 0.0


async def test_dashboard_service_calculates_compliance_and_anomalies() -> None:
    row = empty_row()
    row.update(
        {
            "total_samples": 10,
            "voltage_rms_average": Decimal("220.5"),
            "voltage_rms_minimum": Decimal("218.0"),
            "voltage_rms_maximum": Decimal("234.0"),
            "current_rms_average": Decimal("2.4"),
            "current_rms_minimum": Decimal("0.5"),
            "current_rms_maximum": Decimal("5.1"),
            "frequency_hz_average": Decimal("60.0"),
            "frequency_hz_minimum": Decimal("59.8"),
            "frequency_hz_maximum": Decimal("60.2"),
            "power_factor_average": Decimal("0.95"),
            "power_factor_minimum": Decimal("0.80"),
            "power_factor_maximum": Decimal("1.0"),
            "apparent_power_va_average": Decimal("529.2"),
            "apparent_power_va_minimum": Decimal("110.0"),
            "apparent_power_va_maximum": Decimal("1122.0"),
            "active_power_w_average": Decimal("502.7"),
            "active_power_w_minimum": Decimal("100.0"),
            "active_power_w_maximum": Decimal("1080.0"),
            "voltage_adequate_count": 8,
            "voltage_precarious_count": 1,
            "voltage_critical_count": 1,
            "frequency_adequate_count": 9,
            "frequency_out_of_range_count": 1,
            "anomaly_count": 2,
            "normal_count": 3,
            "not_evaluated_count": 4,
        }
    )

    latest = SimpleNamespace(
        id=UUID("d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96"),
        sequence=10,
        measured_at=END_AT,
        voltage_rms=Decimal("220.5"),
        current_rms=Decimal("2.4"),
        frequency_hz=Decimal("60.0"),
        phase_angle_deg=Decimal("18.4"),
        power_factor=Decimal("0.95"),
        apparent_power_va=Decimal("529.2"),
        active_power_w=Decimal("502.7"),
        voltage_status="adequate",
        frequency_status="adequate",
        anomaly_status="normal",
        firmware_version="1.0.0",
        created_at=END_AT,
    )

    service = DashboardService(None)  # type: ignore[arg-type]
    service.device_repository = FakeDeviceRepository()  # type: ignore[assignment]
    service.measurement_repository = FakeMeasurementRepository(  # type: ignore[assignment]
        row=row,
        latest=latest,
    )

    response = await service.get_summary(
        device_id="ESP32-001",
        start_at=START_AT,
        end_at=END_AT,
    )

    assert response.latest_measurement is not None
    assert response.latest_measurement.sequence == 10
    assert response.compliance.voltage.adequate.percentage == 80.0
    assert response.compliance.frequency.out_of_range.percentage == 10.0
    assert response.anomalies.evaluated_count == 5
    assert response.anomalies.anomaly_percentage == 40.0
    assert response.anomalies.evaluation_coverage_percentage == 50.0
    assert response.anomalies.unknown_count == 1
