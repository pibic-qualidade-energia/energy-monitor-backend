from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app
from app.services.errors import InvalidApiKeyError
from app.services.measurement import MeasurementService


async def fake_create_measurement(self, payload, api_key):  # type: ignore[no-untyped-def]
    assert api_key == "em_test-device-api-key"
    measurement = SimpleNamespace(
        id=UUID("d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96"),
        sequence=payload.sequence,
        measured_at=payload.measured_at,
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
        created_at=datetime(2026, 6, 28, 13, 30, tzinfo=UTC),
    )
    device = SimpleNamespace(device_id=payload.device_id)
    return measurement, device


async def fake_invalid_api_key(self, payload, api_key):  # type: ignore[no-untyped-def]
    raise InvalidApiKeyError


def measurement_payload() -> dict[str, object]:
    return {
        "device_id": "ESP32-001",
        "sequence": 1,
        "measured_at": "2026-06-28T10:30:00-03:00",
        "voltage_rms": 221.7,
        "current_rms": 2.35,
        "frequency_hz": 60.02,
        "phase_angle_deg": 18.4,
        "firmware_version": "1.0.0",
    }


def test_create_measurement_endpoint(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(MeasurementService, "create", fake_create_measurement)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/measurements",
            headers={"X-API-Key": "em_test-device-api-key"},
            json=measurement_payload(),
        )

    assert response.status_code == 201
    body = response.json()
    assert body["device_id"] == "ESP32-001"
    assert body["power_factor"] == 0.948877
    assert body["voltage_status"] == "adequate"
    assert body["anomaly_status"] == "not_evaluated"


def test_create_measurement_requires_api_key() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/measurements",
            json=measurement_payload(),
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "API Key do dispositivo não informada."


def test_create_measurement_rejects_invalid_api_key(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(MeasurementService, "create", fake_invalid_api_key)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/measurements",
            headers={"X-API-Key": "em_invalid"},
            json=measurement_payload(),
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "API Key inválida para o dispositivo informado."
