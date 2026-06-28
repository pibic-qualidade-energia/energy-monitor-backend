from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

from app.core.security import ApiKeyService
from app.schemas.measurement import MeasurementBatchCreate
from app.services.measurement import MeasurementService

DEVICE_DB_ID = UUID("60d73e04-e45a-49fd-959f-cfc8db68ff21")
API_KEY = "em_test-device-api-key"


class FakeDb:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


class FakeDeviceRepository:
    def __init__(self, device) -> None:  # type: ignore[no-untyped-def]
        self.device = device

    async def get_by_device_id(self, device_id: str):  # type: ignore[no-untyped-def]
        assert device_id == "ESP32-001"
        return self.device


class FakeMeasurementRepository:
    def __init__(self, existing) -> None:  # type: ignore[no-untyped-def]
        self.existing = existing
        self.created = []

    async def create_many_ignore_conflicts(self, rows):  # type: ignore[no-untyped-def]
        assert len(rows) == 2
        assert rows[0]["power_factor"] > 0
        assert rows[0]["voltage_status"] == "adequate"

        row = rows[1]
        created = SimpleNamespace(
            id=UUID("e2dc5593-7d09-48ac-9b16-8943f147c3ce"),
            created_at=datetime(2026, 6, 28, 13, 30, 16, tzinfo=UTC),
            **row,
        )
        self.created = [created]
        return self.created

    async def get_by_device_and_sequences(self, *, device_id, sequences):  # type: ignore[no-untyped-def]
        assert device_id == DEVICE_DB_ID
        assert sequences == [100, 101]
        return [self.existing, *self.created]


def make_measurement(sequence: int):  # type: ignore[no-untyped-def]
    return SimpleNamespace(
        id=UUID("d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96"),
        device_id=DEVICE_DB_ID,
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


async def test_batch_service_creates_missing_and_reports_existing_as_duplicate() -> None:
    db = FakeDb()
    service = MeasurementService(db)  # type: ignore[arg-type]
    device = SimpleNamespace(
        id=DEVICE_DB_ID,
        device_id="ESP32-001",
        nominal_voltage=220,
        is_active=True,
        api_key_hash=ApiKeyService.hash(API_KEY, service.settings.api_key_pepper),
    )
    service.device_repository = FakeDeviceRepository(device)  # type: ignore[assignment]
    service.measurement_repository = FakeMeasurementRepository(  # type: ignore[assignment]
        make_measurement(100)
    )

    payload = MeasurementBatchCreate.model_validate(
        {
            "device_id": "ESP32-001",
            "measurements": [
                {
                    "sequence": 100,
                    "measured_at": "2026-06-28T10:30:00-03:00",
                    "voltage_rms": 221.7,
                    "current_rms": 2.35,
                    "frequency_hz": 60.02,
                    "phase_angle_deg": 18.4,
                    "firmware_version": "1.0.0",
                },
                {
                    "sequence": 101,
                    "measured_at": "2026-06-28T10:30:15-03:00",
                    "voltage_rms": 220.9,
                    "current_rms": 2.28,
                    "frequency_hz": 60.01,
                    "phase_angle_deg": 17.9,
                    "firmware_version": "1.0.0",
                },
            ],
        }
    )

    response = await service.create_batch(payload, API_KEY)

    assert response.received_count == 2
    assert response.created_count == 1
    assert response.duplicate_count == 1
    assert response.items[0].status == "duplicate"
    assert response.items[1].status == "created"
    assert response.items[1].measurement.sequence == 101
    assert db.commits == 1
    assert db.rollbacks == 0
