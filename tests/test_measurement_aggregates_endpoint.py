from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.measurement import (
    AggregationInterval,
    FrequencyStatusCounts,
    MeasurementAggregateItem,
    MeasurementAggregateResponse,
    NumericAggregate,
    VoltageStatusCounts,
)
from app.services.errors import DeviceNotFoundError
from app.services.measurement import MeasurementService


def make_numeric(average: float, minimum: float, maximum: float) -> NumericAggregate:
    return NumericAggregate(average=average, minimum=minimum, maximum=maximum)


async def fake_aggregate(self, **kwargs):  # type: ignore[no-untyped-def]
    assert kwargs["device_id"] == "ESP32-001"
    assert kwargs["interval"] == AggregationInterval.TEN_MINUTES
    assert kwargs["timezone_name"] == "America/Araguaina"

    return MeasurementAggregateResponse(
        device_id="ESP32-001",
        interval=AggregationInterval.TEN_MINUTES,
        timezone="America/Araguaina",
        start_at=datetime(2026, 6, 28, 3, 0, tzinfo=UTC),
        end_at=datetime(2026, 6, 28, 4, 0, tzinfo=UTC),
        total_buckets=1,
        total_samples=4,
        items=[
            MeasurementAggregateItem(
                bucket_start=datetime(2026, 6, 28, 3, 0, tzinfo=UTC),
                bucket_end=datetime(2026, 6, 28, 3, 10, tzinfo=UTC),
                sample_count=4,
                voltage_rms=make_numeric(220.5, 219.9, 221.2),
                current_rms=make_numeric(2.4, 2.1, 2.8),
                frequency_hz=make_numeric(60.0, 59.98, 60.02),
                power_factor=make_numeric(0.95, 0.93, 0.97),
                apparent_power_va=make_numeric(529.2, 470.0, 600.0),
                active_power_w=make_numeric(502.7, 450.0, 570.0),
                voltage_status_counts=VoltageStatusCounts(
                    adequate=4,
                    precarious=0,
                    critical=0,
                ),
                frequency_status_counts=FrequencyStatusCounts(
                    adequate=4,
                    out_of_range=0,
                ),
            )
        ],
    )


async def fake_missing_device(self, **kwargs):  # type: ignore[no-untyped-def]
    raise DeviceNotFoundError


def test_aggregate_measurements_requires_admin_key() -> None:
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/measurements/aggregates",
            params={
                "device_id": "ESP32-001",
                "start_at": "2026-06-28T00:00:00-03:00",
                "end_at": "2026-06-28T01:00:00-03:00",
            },
        )

    assert response.status_code == 401


def test_aggregate_measurements(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(MeasurementService, "aggregate", fake_aggregate)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/measurements/aggregates",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={
                "device_id": "ESP32-001",
                "start_at": "2026-06-28T00:00:00-03:00",
                "end_at": "2026-06-28T01:00:00-03:00",
                "interval": "10m",
                "timezone": "America/Araguaina",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["device_id"] == "ESP32-001"
    assert body["interval"] == "10m"
    assert body["total_buckets"] == 1
    assert body["total_samples"] == 4
    assert body["items"][0]["sample_count"] == 4
    assert body["items"][0]["voltage_rms"]["average"] == 220.5
    assert body["items"][0]["voltage_status_counts"]["adequate"] == 4


def test_aggregate_measurements_rejects_invalid_timezone() -> None:
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/measurements/aggregates",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={
                "device_id": "ESP32-001",
                "start_at": "2026-06-28T00:00:00-03:00",
                "end_at": "2026-06-28T01:00:00-03:00",
                "timezone": "Palmas/TO",
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"] == (
        "timezone deve ser um fuso IANA válido, como America/Araguaina."
    )


def test_aggregate_measurements_returns_404_for_unknown_device(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(MeasurementService, "aggregate", fake_missing_device)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/measurements/aggregates",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={
                "device_id": "ESP32-999",
                "start_at": "2026-06-28T00:00:00-03:00",
                "end_at": "2026-06-28T01:00:00-03:00",
            },
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dispositivo não cadastrado."
