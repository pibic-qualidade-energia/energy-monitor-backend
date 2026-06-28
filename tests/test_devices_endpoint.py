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


def make_device(  # type: ignore[no-untyped-def]
    *,
    device_id="ESP32-001",
    name="Protótipo principal",
    is_active=True,
):
    now = datetime(2026, 6, 28, 17, 0, tzinfo=UTC)
    return SimpleNamespace(
        id=UUID("60d73e04-e45a-49fd-959f-cfc8db68ff21"),
        device_id=device_id,
        name=name,
        nominal_voltage=220,
        is_active=is_active,
        api_key_prefix="em_abcdefghi",
        api_key_created_at=now,
        created_at=now,
        updated_at=now,
    )


async def fake_list_devices(  # type: ignore[no-untyped-def]
    self,
    *,
    search,
    is_active,
    page,
    page_size,
    sort_order,
):
    assert search == "ESP32"
    assert is_active is True
    assert page == 1
    assert page_size == 10
    assert sort_order.value == "asc"
    return [make_device()], 1


async def fake_get_device(self, device_id):  # type: ignore[no-untyped-def]
    assert device_id == "ESP32-001"
    return make_device()


async def fake_update_device(self, device_id, payload):  # type: ignore[no-untyped-def]
    assert device_id == "ESP32-001"
    assert payload.model_dump(exclude_unset=True) == {
        "name": "Laboratório de Energia",
        "is_active": True,
    }
    return make_device(name="Laboratório de Energia", is_active=True)


async def fake_deactivate_device(self, device_id):  # type: ignore[no-untyped-def]
    assert device_id == "ESP32-001"
    return make_device(is_active=False)


async def fake_device_not_found(self, *args, **kwargs):  # type: ignore[no-untyped-def]
    from app.services.errors import DeviceNotFoundError

    raise DeviceNotFoundError


def test_list_devices_requires_admin_api_key() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/devices")

    assert response.status_code == 401


def test_list_devices_with_filters_and_pagination(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DeviceService, "list", fake_list_devices)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/devices",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            params={
                "search": "ESP32",
                "is_active": "true",
                "page": 1,
                "page_size": 10,
                "sort_order": "asc",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["total_items"] == 1
    assert body["total_pages"] == 1
    assert body["has_next"] is False
    assert body["has_previous"] is False
    assert body["items"][0]["device_id"] == "ESP32-001"


def test_get_device(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DeviceService, "get", fake_get_device)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/devices/ESP32-001",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
        )

    assert response.status_code == 200
    assert response.json()["device_id"] == "ESP32-001"


def test_get_device_returns_404(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DeviceService, "get", fake_device_not_found)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/devices/NOT-FOUND",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dispositivo não cadastrado."


def test_update_device(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DeviceService, "update", fake_update_device)

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/devices/ESP32-001",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            json={"name": "Laboratório de Energia", "is_active": True},
        )

    assert response.status_code == 200
    assert response.json()["name"] == "Laboratório de Energia"
    assert response.json()["is_active"] is True


def test_update_device_rejects_empty_payload() -> None:
    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/devices/ESP32-001",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
            json={},
        )

    assert response.status_code == 422


def test_deactivate_device_without_deleting_history(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DeviceService, "deactivate", fake_deactivate_device)

    with TestClient(app) as client:
        response = client.delete(
            "/api/v1/devices/ESP32-001",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
        )

    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_deactivate_device_returns_404(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(DeviceService, "deactivate", fake_device_not_found)

    with TestClient(app) as client:
        response = client.delete(
            "/api/v1/devices/NOT-FOUND",
            headers={"X-Admin-Key": "dev-admin-key-change-me"},
        )

    assert response.status_code == 404
