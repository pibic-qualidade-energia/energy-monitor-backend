from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status


def validate_period(start_at: datetime | None, end_at: datetime | None) -> None:
    for field_name, value in (("start_at", start_at), ("end_at", end_at)):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{field_name} deve conter o fuso horário.",
            )

    if start_at is not None and end_at is not None and start_at > end_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="start_at não pode ser posterior a end_at.",
        )


def resolve_period(
    start_at: datetime | None,
    end_at: datetime | None,
    *,
    default_duration: timedelta = timedelta(hours=24),
) -> tuple[datetime, datetime]:
    validate_period(start_at, end_at)

    resolved_end = end_at or datetime.now(UTC)
    resolved_start = start_at or resolved_end - default_duration

    validate_period(resolved_start, resolved_end)
    return resolved_start, resolved_end
