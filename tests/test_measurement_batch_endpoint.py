from datetime import UTC, datetime
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.measurement import (
    MeasurementBatchItemResponse,
    MeasurementBatchItemStatus,
    MeasurementBatchResponse,
    MeasurementResponse,
)
from app.services.errors import DeviceInactiveError, InvalidApiKeyError
from app.services.measurement import MeasurementService


def batch_payload() -> dict[str, object]:
    return {
        "device_id": "ESP32-001",
        "measurements": [
            {
                "sequence": 10,
                "measured_at": "2026-06-28T10:30:00-03:00",
                "voltage_rms": 221.7,
                "current_rms": 2.35,
                "frequency_hz": 60.02,
                "phase_angle_deg": 18.4,
                "firmware_version": "1.0.0",
            },
            {
                "sequence": 11,
                "measured_at": "2026-06-28T10:30:15-03:00",
                "voltage_rms": 220.9,
                "current_rms": 2.28,
                "frequency_hz": 60.01,
                "phase_angle_deg": 17.9,
                "firmware_version": "1.0.0",
            },
        ],
    }


def measurement_response(sequence: int, measurement_id: str) -> MeasurementResponse:
    return MeasurementResponse(
        id=UUID(measurement_id),
        device_id="ESP32-001",
        sequence=sequence,
        measured_at=datetime(2026, 6, 28, 13, 30, tzinfo=UTC),
        voltage_rms=221.7,
        current_rms=2.35,
        frequency_hz=60.02,
        phase_angle_deg=18.4,
        power_factor=0.948877,
        apparent_power_va=520.995,
        active_power_w=494.3597,
        voltage_status="adequate",
        frequency_status="adequate",
        anomaly_status="not_evaluated",
        firmware_version="1.0.0",
        created_at=datetime(2026, 6, 28, 13, 30, 1, tzinfo=UTC),
    )


async def fake_create_batch(self, payload, api_key):  # type: ignore[no-untyped-def]
    assert api_key == "em_test-device-api-key"
    assert payload.device_id == "ESP32-001"
    return MeasurementBatchResponse(
        device_id="ESP32-001",
        received_count=2,
        created_count=1,
        duplicate_count=1,
        items=[
            MeasurementBatchItemResponse(
                sequence=10,
                status=MeasurementBatchItemStatus.DUPLICATE,
                measurement=measurement_response(
                    10,
                    "d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96",
                ),
            ),
            MeasurementBatchItemResponse(
                sequence=11,
                status=MeasurementBatchItemStatus.CREATED,
                measurement=measurement_response(
                    11,
                    "e2dc5593-7d09-48ac-9b16-8943f147c3ce",
                ),
            ),
        ],
    )


async def fake_invalid_api_key(self, payload, api_key):  # type: ignore[no-untyped-def]
    raise InvalidApiKeyError


async def fake_inactive_device(self, payload, api_key):  # type: ignore[no-untyped-def]
    raise DeviceInactiveError


def test_create_measurement_batch_endpoint(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(MeasurementService, "create_batch", fake_create_batch)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/measurements/batch",
            headers={"X-API-Key": "em_test-device-api-key"},
            json=batch_payload(),
        )

    assert response.status_code == 200
    body = response.json()
    assert body["received_count"] == 2
    assert body["created_count"] == 1
    assert body["duplicate_count"] == 1
    assert body["items"][0]["status"] == "duplicate"
    assert body["items"][1]["status"] == "created"


def test_create_measurement_batch_requires_api_key() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/measurements/batch",
            json=batch_payload(),
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "API Key do dispositivo não informada."


def test_create_measurement_batch_rejects_invalid_api_key(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(MeasurementService, "create_batch", fake_invalid_api_key)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/measurements/batch",
            headers={"X-API-Key": "em_invalid"},
            json=batch_payload(),
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "API Key inválida para o dispositivo informado."


def test_create_measurement_batch_rejects_inactive_device(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(MeasurementService, "create_batch", fake_inactive_device)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/measurements/batch",
            headers={"X-API-Key": "em_test-device-api-key"},
            json=batch_payload(),
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Dispositivo inativo."


def test_create_measurement_batch_rejects_duplicate_sequences_in_payload() -> None:
    payload = batch_payload()
    measurements = payload["measurements"]
    assert isinstance(measurements, list)
    measurements[1]["sequence"] = 10

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/measurements/batch",
            headers={"X-API-Key": "em_test-device-api-key"},
            json=payload,
        )

    assert response.status_code == 422
    assert "Cada sequence deve aparecer apenas uma vez no lote" in str(response.json())
