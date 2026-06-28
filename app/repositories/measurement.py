from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, case, func, literal, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device import Device
from app.models.measurement import Measurement
from app.schemas.measurement import AggregationInterval, MeasurementSortOrder


class MeasurementRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_device_and_sequence(
        self,
        *,
        device_id: UUID,
        sequence: int,
    ) -> Measurement | None:
        result = await self.db.execute(
            select(Measurement).where(
                Measurement.device_id == device_id,
                Measurement.sequence == sequence,
            )
        )
        return result.scalar_one_or_none()

    async def get_latest_by_device(
        self,
        *,
        device_db_id: UUID,
    ) -> Measurement | None:
        result = await self.db.execute(
            select(Measurement)
            .where(Measurement.device_id == device_db_id)
            .order_by(Measurement.measured_at.desc(), Measurement.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def summarize_by_period(
        self,
        *,
        device_db_id: UUID,
        start_at: datetime,
        end_at: datetime,
    ) -> dict[str, Any]:
        query = select(
            func.count(Measurement.id).label("total_samples"),
            func.avg(Measurement.voltage_rms).label("voltage_rms_average"),
            func.min(Measurement.voltage_rms).label("voltage_rms_minimum"),
            func.max(Measurement.voltage_rms).label("voltage_rms_maximum"),
            func.avg(Measurement.current_rms).label("current_rms_average"),
            func.min(Measurement.current_rms).label("current_rms_minimum"),
            func.max(Measurement.current_rms).label("current_rms_maximum"),
            func.avg(Measurement.frequency_hz).label("frequency_hz_average"),
            func.min(Measurement.frequency_hz).label("frequency_hz_minimum"),
            func.max(Measurement.frequency_hz).label("frequency_hz_maximum"),
            func.avg(Measurement.power_factor).label("power_factor_average"),
            func.min(Measurement.power_factor).label("power_factor_minimum"),
            func.max(Measurement.power_factor).label("power_factor_maximum"),
            func.avg(Measurement.apparent_power_va).label("apparent_power_va_average"),
            func.min(Measurement.apparent_power_va).label("apparent_power_va_minimum"),
            func.max(Measurement.apparent_power_va).label("apparent_power_va_maximum"),
            func.avg(Measurement.active_power_w).label("active_power_w_average"),
            func.min(Measurement.active_power_w).label("active_power_w_minimum"),
            func.max(Measurement.active_power_w).label("active_power_w_maximum"),
            func.sum(case((Measurement.voltage_status == "adequate", 1), else_=0)).label(
                "voltage_adequate_count"
            ),
            func.sum(case((Measurement.voltage_status == "precarious", 1), else_=0)).label(
                "voltage_precarious_count"
            ),
            func.sum(case((Measurement.voltage_status == "critical", 1), else_=0)).label(
                "voltage_critical_count"
            ),
            func.sum(case((Measurement.frequency_status == "adequate", 1), else_=0)).label(
                "frequency_adequate_count"
            ),
            func.sum(
                case(
                    (Measurement.frequency_status == "out_of_range", 1),
                    else_=0,
                )
            ).label("frequency_out_of_range_count"),
            func.sum(case((Measurement.anomaly_status == "anomaly", 1), else_=0)).label(
                "anomaly_count"
            ),
            func.sum(case((Measurement.anomaly_status == "normal", 1), else_=0)).label(
                "normal_count"
            ),
            func.sum(case((Measurement.anomaly_status == "not_evaluated", 1), else_=0)).label(
                "not_evaluated_count"
            ),
        ).where(
            Measurement.device_id == device_db_id,
            Measurement.measured_at >= start_at,
            Measurement.measured_at <= end_at,
        )

        result = await self.db.execute(query)
        return dict(result.one()._mapping)

    async def get_by_id_with_device(
        self,
        measurement_id: UUID,
    ) -> tuple[Measurement, Device] | None:
        result = await self.db.execute(
            select(Measurement, Device)
            .join(Device, Device.id == Measurement.device_id)
            .where(Measurement.id == measurement_id)
        )
        row = result.one_or_none()
        if row is None:
            return None
        return row[0], row[1]

    async def list_with_devices(
        self,
        *,
        device_id: str | None,
        start_at: datetime | None,
        end_at: datetime | None,
        page: int,
        page_size: int,
        sort_order: MeasurementSortOrder,
    ) -> tuple[list[tuple[Measurement, Device]], int]:
        conditions = []

        if device_id is not None:
            conditions.append(Device.device_id == device_id)
        if start_at is not None:
            conditions.append(Measurement.measured_at >= start_at)
        if end_at is not None:
            conditions.append(Measurement.measured_at <= end_at)

        base_query = select(Measurement, Device).join(
            Device,
            Device.id == Measurement.device_id,
        )
        count_query = (
            select(func.count(Measurement.id))
            .select_from(Measurement)
            .join(Device, Device.id == Measurement.device_id)
        )

        if conditions:
            base_query = base_query.where(*conditions)
            count_query = count_query.where(*conditions)

        ordering = (
            (Measurement.measured_at.asc(), Measurement.id.asc())
            if sort_order == MeasurementSortOrder.ASC
            else (Measurement.measured_at.desc(), Measurement.id.desc())
        )

        base_query = base_query.order_by(*ordering).offset((page - 1) * page_size).limit(page_size)

        rows_result = await self.db.execute(base_query)
        total_result = await self.db.execute(count_query)

        rows = [(row[0], row[1]) for row in rows_result.all()]
        total = total_result.scalar_one()
        return rows, total

    async def aggregate_by_period(
        self,
        *,
        device_db_id: UUID,
        start_at: datetime,
        end_at: datetime,
        interval: AggregationInterval,
        timezone_name: str,
    ) -> list[dict[str, Any]]:
        stride_sql = {
            AggregationInterval.TEN_MINUTES: "INTERVAL '10 minutes'",
            AggregationInterval.HOUR: "INTERVAL '1 hour'",
            AggregationInterval.DAY: "INTERVAL '1 day'",
        }[interval]
        stride = text(stride_sql)

        local_measured_at = func.timezone(timezone_name, Measurement.measured_at)
        local_origin = literal(
            datetime(1970, 1, 1),
            type_=DateTime(timezone=False),
        )
        local_bucket_start = func.date_bin(stride, local_measured_at, local_origin)
        bucket_start = func.timezone(timezone_name, local_bucket_start).label("bucket_start")
        bucket_end = func.timezone(
            timezone_name,
            local_bucket_start + stride,
        ).label("bucket_end")

        query = (
            select(
                bucket_start,
                bucket_end,
                func.count(Measurement.id).label("sample_count"),
                func.avg(Measurement.voltage_rms).label("voltage_rms_average"),
                func.min(Measurement.voltage_rms).label("voltage_rms_minimum"),
                func.max(Measurement.voltage_rms).label("voltage_rms_maximum"),
                func.avg(Measurement.current_rms).label("current_rms_average"),
                func.min(Measurement.current_rms).label("current_rms_minimum"),
                func.max(Measurement.current_rms).label("current_rms_maximum"),
                func.avg(Measurement.frequency_hz).label("frequency_hz_average"),
                func.min(Measurement.frequency_hz).label("frequency_hz_minimum"),
                func.max(Measurement.frequency_hz).label("frequency_hz_maximum"),
                func.avg(Measurement.power_factor).label("power_factor_average"),
                func.min(Measurement.power_factor).label("power_factor_minimum"),
                func.max(Measurement.power_factor).label("power_factor_maximum"),
                func.avg(Measurement.apparent_power_va).label("apparent_power_va_average"),
                func.min(Measurement.apparent_power_va).label("apparent_power_va_minimum"),
                func.max(Measurement.apparent_power_va).label("apparent_power_va_maximum"),
                func.avg(Measurement.active_power_w).label("active_power_w_average"),
                func.min(Measurement.active_power_w).label("active_power_w_minimum"),
                func.max(Measurement.active_power_w).label("active_power_w_maximum"),
                func.sum(case((Measurement.voltage_status == "adequate", 1), else_=0)).label(
                    "voltage_adequate_count"
                ),
                func.sum(case((Measurement.voltage_status == "precarious", 1), else_=0)).label(
                    "voltage_precarious_count"
                ),
                func.sum(case((Measurement.voltage_status == "critical", 1), else_=0)).label(
                    "voltage_critical_count"
                ),
                func.sum(case((Measurement.frequency_status == "adequate", 1), else_=0)).label(
                    "frequency_adequate_count"
                ),
                func.sum(
                    case(
                        (Measurement.frequency_status == "out_of_range", 1),
                        else_=0,
                    )
                ).label("frequency_out_of_range_count"),
            )
            .where(
                Measurement.device_id == device_db_id,
                Measurement.measured_at >= start_at,
                Measurement.measured_at <= end_at,
            )
            .group_by(local_bucket_start)
            .order_by(local_bucket_start.asc())
        )

        result = await self.db.execute(query)
        return [dict(row._mapping) for row in result.all()]

    async def get_by_device_and_sequences(
        self,
        *,
        device_id: UUID,
        sequences: list[int],
    ) -> list[Measurement]:
        if not sequences:
            return []

        result = await self.db.execute(
            select(Measurement).where(
                Measurement.device_id == device_id,
                Measurement.sequence.in_(sequences),
            )
        )
        return list(result.scalars().all())

    async def create_many_ignore_conflicts(
        self,
        rows: list[dict[str, Any]],
    ) -> list[Measurement]:
        if not rows:
            return []

        statement = (
            insert(Measurement)
            .values(rows)
            .on_conflict_do_nothing(constraint="uq_measurements_device_sequence")
            .returning(Measurement)
        )
        result = await self.db.execute(statement)
        return list(result.scalars().all())

    async def create(
        self,
        *,
        device_id: UUID,
        sequence: int,
        measured_at: datetime,
        voltage_rms: Decimal,
        current_rms: Decimal,
        frequency_hz: Decimal,
        phase_angle_deg: Decimal,
        power_factor: Decimal,
        apparent_power_va: Decimal,
        active_power_w: Decimal,
        voltage_status: str,
        frequency_status: str,
        anomaly_status: str,
        firmware_version: str | None,
    ) -> Measurement:
        measurement = Measurement(
            device_id=device_id,
            sequence=sequence,
            measured_at=measured_at,
            voltage_rms=voltage_rms,
            current_rms=current_rms,
            frequency_hz=frequency_hz,
            phase_angle_deg=phase_angle_deg,
            power_factor=power_factor,
            apparent_power_va=apparent_power_va,
            active_power_w=active_power_w,
            voltage_status=voltage_status,
            frequency_status=frequency_status,
            anomaly_status=anomaly_status,
            firmware_version=firmware_version,
        )
        self.db.add(measurement)
        await self.db.flush()
        return measurement
