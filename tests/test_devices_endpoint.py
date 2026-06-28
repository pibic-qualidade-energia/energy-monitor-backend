from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app
from app.services.device import DeviceService


async def fake_create_device(self, payload):  # type: ignore[no-untyped-def]
    now = datetime(2026, 6, 28, 15, 0, tzinfo=UTC)
    device = SimpleNamespace(
        id=UUID("60d73e04-e45a-49fd-959f-cfc8db68ff21"),
        device_id=payload.device_id,
        name=payload.name,
        nominal_voltage=payload.nominal_voltage,
        is_active=True,
        api_key_prefix="em_abcdefghi",
        api_key_created_at=now,
        created_at=now,
        updated_at=now,
    )
    return device, "em_abcdefghijklmnopqrstuvwxyz"


async def fake_rotate_api_key(self, device_id):  # type: ignore[no-untyped-def]
    now = datetime(2026, 6, 28, 16, 0, tzinfo=UTC)
    device = SimpleNamespace(
        id=UUID("60d73e04-e45a-49fd-959f-cfc8db68ff21"),
        device_id=device_id,
        name="Protótipo principal",
        nominal_voltage=220,
        is_active=True,
        api_key_prefix="em_newkey123",
        api_key_created_at=now,
        created_at=now,
        updated_at=now,
    )
    return device, "em_newkey123456789"


def test_create_device_requires_admin_api_key() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/devices",
            json={
                "device_id": "ESP32-001",
                "name": "Protótipo principal",
                "nominal_voltage": 220,
            },
        )

    assert response.status_code == 401


def test_create_device_returns_api_key_once(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DeviceService, "create", fake_create_device)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/devices",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            json={
                "device_id": "ESP32-001",
                "name": "Protótipo principal",
                "nominal_voltage": 220,
            },
        )

    assert response.status_code == 201
    assert response.json()["api_key"] == "em_abcdefghijklmnopqrstuvwxyz"
    assert response.json()["api_key_prefix"] == "em_abcdefghi"


def test_rotate_device_api_key(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DeviceService, "rotate_api_key", fake_rotate_api_key)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/devices/ESP32-001/rotate-api-key",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
        )

    assert response.status_code == 200
    assert response.json()["api_key"] == "em_newkey123456789"
