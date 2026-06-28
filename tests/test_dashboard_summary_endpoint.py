from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.dashboard import (
    DashboardAnomalySummary,
    DashboardComplianceSummary,
    DashboardCountPercentage,
    DashboardDeviceSummary,
    DashboardFrequencyCompliance,
    DashboardIndicatorsSummary,
    DashboardNumericSummary,
    DashboardPeriodSummary,
    DashboardSummaryResponse,
    DashboardVoltageCompliance,
)
from app.services.dashboard import DashboardService
from app.services.errors import DeviceNotFoundError


def numeric(average: float, minimum: float, maximum: float) -> DashboardNumericSummary:
    return DashboardNumericSummary(
        average=average,
        minimum=minimum,
        maximum=maximum,
    )


def make_summary(start_at: datetime, end_at: datetime) -> DashboardSummaryResponse:
    return DashboardSummaryResponse(
        device=DashboardDeviceSummary(
            device_id="ESP32-001",
            name="Protótipo principal",
            nominal_voltage=220,
            is_active=True,
        ),
        period=DashboardPeriodSummary(start_at=start_at, end_at=end_at),
        latest_measurement=None,
        indicators=DashboardIndicatorsSummary(
            total_samples=100,
            voltage_rms=numeric(220.5, 218.0, 233.5),
            current_rms=numeric(2.4, 0.5, 5.1),
            frequency_hz=numeric(60.0, 59.8, 60.2),
            power_factor=numeric(0.95, 0.8, 1.0),
            apparent_power_va=numeric(529.2, 110.0, 1122.0),
            active_power_w=numeric(502.7, 100.0, 1080.0),
        ),
        compliance=DashboardComplianceSummary(
            voltage=DashboardVoltageCompliance(
                adequate=DashboardCountPercentage(count=95, percentage=95.0),
                precarious=DashboardCountPercentage(count=4, percentage=4.0),
                critical=DashboardCountPercentage(count=1, percentage=1.0),
            ),
            frequency=DashboardFrequencyCompliance(
                adequate=DashboardCountPercentage(count=98, percentage=98.0),
                out_of_range=DashboardCountPercentage(count=2, percentage=2.0),
            ),
        ),
        anomalies=DashboardAnomalySummary(
            anomaly_count=2,
            normal_count=78,
            not_evaluated_count=20,
            unknown_count=0,
            evaluated_count=80,
            anomaly_percentage=2.5,
            evaluation_coverage_percentage=80.0,
        ),
    )


async def fake_summary(self, **kwargs):  # type: ignore[no-untyped-def]
    assert kwargs["device_id"] == "ESP32-001"
    assert kwargs["start_at"] == datetime(2026, 6, 27, 3, 0, tzinfo=UTC)
    assert kwargs["end_at"] == datetime(2026, 6, 28, 3, 0, tzinfo=UTC)
    return make_summary(kwargs["start_at"], kwargs["end_at"])


async def fake_default_period_summary(self, **kwargs):  # type: ignore[no-untyped-def]
    assert kwargs["device_id"] == "ESP32-001"
    assert kwargs["start_at"].tzinfo is not None
    assert kwargs["end_at"].tzinfo is not None
    assert kwargs["end_at"] - kwargs["start_at"] == timedelta(hours=24)
    return make_summary(kwargs["start_at"], kwargs["end_at"])


async def fake_missing_device(self, **kwargs):  # type: ignore[no-untyped-def]
    raise DeviceNotFoundError


def test_dashboard_summary_requires_admin_key() -> None:
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/dashboard/summary",
            params={"device_id": "ESP32-001"},
        )

    assert response.status_code == 401


def test_dashboard_summary(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DashboardService, "get_summary", fake_summary)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/dashboard/summary",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={
                "device_id": "ESP32-001",
                "start_at": "2026-06-27T00:00:00-03:00",
                "end_at": "2026-06-28T00:00:00-03:00",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["device"]["device_id"] == "ESP32-001"
    assert body["indicators"]["total_samples"] == 100
    assert body["compliance"]["voltage"]["adequate"]["percentage"] == 95.0
    assert body["anomalies"]["anomaly_percentage"] == 2.5


def test_dashboard_summary_defaults_to_last_24_hours(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DashboardService, "get_summary", fake_default_period_summary)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/dashboard/summary",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={"device_id": "ESP32-001"},
        )

    assert response.status_code == 200


def test_dashboard_summary_rejects_inverted_period() -> None:
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/dashboard/summary",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={
                "device_id": "ESP32-001",
                "start_at": "2026-06-30T00:00:00Z",
                "end_at": "2026-06-01T00:00:00Z",
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"] == "start_at não pode ser posterior a end_at."


def test_dashboard_summary_returns_404_for_unknown_device(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DashboardService, "get_summary", fake_missing_device)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/dashboard/summary",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={"device_id": "ESP32-999"},
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dispositivo não cadastrado."
