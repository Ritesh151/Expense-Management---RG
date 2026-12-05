from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import status

from app.core.exceptions import AppException


class DatePeriodPreset(StrEnum):
    TODAY = "today"
    THIS_WEEK = "this_week"
    THIS_MONTH = "this_month"
    LAST_MONTH = "last_month"
    LAST_3_MONTHS = "last_3_months"
    THIS_YEAR = "this_year"
    CUSTOM = "custom"


@dataclass(frozen=True)
class DateWindow:
    """Half-open UTC date window [start_utc, end_utc) with local calendar labels."""

    start_utc: datetime
    end_utc: datetime
    prev_start_utc: datetime
    prev_end_utc: datetime
    local_start_date: date
    local_end_date_inclusive: date
    target_month: str
    timezone: str


def validate_timezone(tz_name: str) -> ZoneInfo:
    """Validate an IANA timezone name."""
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise AppException(
            code="INVALID_TIMEZONE",
            message=f"Unsupported timezone '{tz_name}'",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc


def _month_start(year: int, month: int, tz: ZoneInfo) -> datetime:
    return datetime(year, month, 1, 0, 0, 0, tzinfo=tz)


def _shift_months(year: int, month: int, delta: int) -> tuple[int, int]:
    total = (year * 12 + (month - 1)) + delta
    new_year, new_month_zero = divmod(total, 12)
    return new_year, new_month_zero + 1


def resolve_date_window(
    *,
    period: DatePeriodPreset,
    timezone_name: str = "UTC",
    start_date: date | None = None,
    end_date: date | None = None,
    week_starts_on: str = "monday",
    now_utc: datetime | None = None,
) -> DateWindow:
    """
    Compute exact [start_utc, end_utc) and previous-period [prev_start_utc, prev_end_utc)
    boundaries in the user's configured timezone.
    """
    tz = validate_timezone(timezone_name)
    reference_utc = now_utc or datetime.now(UTC)
    if reference_utc.tzinfo is None:
        reference_utc = reference_utc.replace(tzinfo=UTC)
    local_now = reference_utc.astimezone(tz)
    today = local_now.date()

    if period == DatePeriodPreset.TODAY:
        local_start = datetime(today.year, today.month, today.day, 0, 0, 0, tzinfo=tz)
        local_end = local_start + timedelta(days=1)
        prev_start = local_start - timedelta(days=1)
        prev_end = local_start

    elif period == DatePeriodPreset.THIS_WEEK:
        start_weekday = 6 if week_starts_on == "sunday" else 0
        days_since_start = (today.weekday() - start_weekday) % 7
        week_start_date = today - timedelta(days=days_since_start)
        local_start = datetime(
            week_start_date.year,
            week_start_date.month,
            week_start_date.day,
            0,
            0,
            0,
            tzinfo=tz,
        )
        local_end = local_start + timedelta(days=7)
        prev_start = local_start - timedelta(days=7)
        prev_end = local_start

    elif period == DatePeriodPreset.THIS_MONTH:
        local_start = _month_start(today.year, today.month, tz)
        next_y, next_m = _shift_months(today.year, today.month, 1)
        local_end = _month_start(next_y, next_m, tz)
        prev_y, prev_m = _shift_months(today.year, today.month, -1)
        prev_start = _month_start(prev_y, prev_m, tz)
        prev_end = local_start

    elif period == DatePeriodPreset.LAST_MONTH:
        end_y, end_m = today.year, today.month
        start_y, start_m = _shift_months(today.year, today.month, -1)
        prev_y, prev_m = _shift_months(today.year, today.month, -2)
        local_start = _month_start(start_y, start_m, tz)
        local_end = _month_start(end_y, end_m, tz)
        prev_start = _month_start(prev_y, prev_m, tz)
        prev_end = local_start

    elif period == DatePeriodPreset.LAST_3_MONTHS:
        start_y, start_m = _shift_months(today.year, today.month, -2)
        next_y, next_m = _shift_months(today.year, today.month, 1)
        prev_y, prev_m = _shift_months(today.year, today.month, -5)
        local_start = _month_start(start_y, start_m, tz)
        local_end = _month_start(next_y, next_m, tz)
        prev_start = _month_start(prev_y, prev_m, tz)
        prev_end = local_start

    elif period == DatePeriodPreset.THIS_YEAR:
        local_start = datetime(today.year, 1, 1, 0, 0, 0, tzinfo=tz)
        local_end = datetime(today.year + 1, 1, 1, 0, 0, 0, tzinfo=tz)
        prev_start = datetime(today.year - 1, 1, 1, 0, 0, 0, tzinfo=tz)
        prev_end = local_start

    else:  # DatePeriodPreset.CUSTOM
        if start_date is None or end_date is None:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="start_date and end_date are required for custom period",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if start_date > end_date:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="start_date must be on or before end_date",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        span_days = (end_date - start_date).days + 1
        if span_days > 1826:
            raise AppException(
                code="DATE_RANGE_TOO_LARGE",
                message="Custom date range cannot exceed 5 years",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        local_start = datetime(
            start_date.year, start_date.month, start_date.day, 0, 0, 0, tzinfo=tz
        )
        end_exclusive = end_date + timedelta(days=1)
        local_end = datetime(
            end_exclusive.year,
            end_exclusive.month,
            end_exclusive.day,
            0,
            0,
            0,
            tzinfo=tz,
        )
        prev_start_date = start_date - timedelta(days=span_days)
        prev_start = datetime(
            prev_start_date.year,
            prev_start_date.month,
            prev_start_date.day,
            0,
            0,
            0,
            tzinfo=tz,
        )
        prev_end = local_start

    inclusive_end_local = (local_end - timedelta(seconds=1)).date()
    return DateWindow(
        start_utc=local_start.astimezone(UTC),
        end_utc=local_end.astimezone(UTC),
        prev_start_utc=prev_start.astimezone(UTC),
        prev_end_utc=prev_end.astimezone(UTC),
        local_start_date=local_start.date(),
        local_end_date_inclusive=inclusive_end_local,
        target_month=f"{inclusive_end_local.year:04d}-{inclusive_end_local.month:02d}",
        timezone=timezone_name,
    )
