from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app
from app.services.errors import MeasurementNotFoundError
from app.services.measurement import MeasurementService


def make_measurement(sequence: int = 10):
    return SimpleNamespace(
        id=UUID("d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96"),
        sequence=sequence,
        measured_at=datetime(2026, 6, 28, 13, 30, tzinfo=UTC),
        voltage_rms=Decimal("221.7000"),
        current_rms=Decimal("2.3500"),
        frequency_hz=Decimal("60.0200"),
        phase_angle_deg=Decimal("18.400"),
        power_factor=Decimal("0.948877"),
        apparent_power_va=Decimal("520.9950"),
        active_power_w=Decimal("494.3597"),
        voltage_status="adequate",
        frequency_status="adequate",
        anomaly_status="not_evaluated",
        firmware_version="1.0.0",
        created_at=datetime(2026, 6, 28, 13, 30, 1, tzinfo=UTC),
    )


def make_device():
    return SimpleNamespace(device_id="ESP32-001")


async def fake_list_measurements(self, **kwargs):  # type: ignore[no-untyped-def]
    assert kwargs["device_id"] == "ESP32-001"
    assert kwargs["page"] == 1
    assert kwargs["page_size"] == 20
    assert kwargs["sort_order"] == "desc"
    return [(make_measurement(), make_device())], 41


async def fake_get_measurement(self, measurement_id):  # type: ignore[no-untyped-def]
    assert measurement_id == UUID("d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96")
    return make_measurement(), make_device()


async def fake_missing_measurement(self, measurement_id):  # type: ignore[no-untyped-def]
    raise MeasurementNotFoundError


def test_list_measurements_requires_admin_key() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/measurements")

    assert response.status_code == 401


def test_list_measurements_with_pagination_and_filters(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(MeasurementService, "list", fake_list_measurements)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/measurements",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={
                "device_id": "ESP32-001",
                "start_at": "2026-06-01T00:00:00-03:00",
                "end_at": "2026-06-30T23:59:59-03:00",
                "page": 1,
                "page_size": 20,
                "sort_order": "desc",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["total_items"] == 41
    assert body["total_pages"] == 3
    assert body["has_next"] is True
    assert body["has_previous"] is False
    assert len(body["items"]) == 1
    assert body["items"][0]["device_id"] == "ESP32-001"


def test_list_measurements_rejects_inverted_period() -> None:
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/measurements",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={
                "start_at": "2026-06-30T00:00:00Z",
                "end_at": "2026-06-01T00:00:00Z",
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"] == "start_at não pode ser posterior a end_at."


def test_list_measurements_rejects_datetime_without_timezone() -> None:
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/measurements",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={"start_at": "2026-06-01T00:00:00"},
        )

    assert response.status_code == 422
    assert response.json()["detail"] == "start_at deve conter o fuso horário."


def test_get_measurement_by_id(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(MeasurementService, "get_by_id", fake_get_measurement)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/measurements/d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
        )

    assert response.status_code == 200
    assert response.json()["id"] == "d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96"


def test_get_measurement_returns_404(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(MeasurementService, "get_by_id", fake_missing_measurement)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/measurements/d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Medição não encontrada."
