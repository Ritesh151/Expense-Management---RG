from calendar import monthrange
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo


class RecurringFrequency(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    HALF_YEARLY = "half_yearly"
    YEARLY = "yearly"
    CUSTOM = "custom"


def _add_months_local(
    dt: datetime,
    months: int,
    anchor_day: int | None = None,
) -> datetime:
    """
    Advance by `months` calendar months.
    Month-end policy: clamp target day to min(anchor_day or dt.day, monthrange(year, month)[1]).
    """
    total_months = (dt.year * 12 + (dt.month - 1)) + months
    new_year, new_month_zero = divmod(total_months, 12)
    new_month = new_month_zero + 1
    max_day = monthrange(new_year, new_month)[1]
    desired_day = anchor_day if anchor_day is not None else dt.day
    new_day = min(max(1, desired_day), max_day)
    return dt.replace(year=new_year, month=new_month, day=new_day)


def compute_next_occurrence_utc(
    *,
    current_utc: datetime,
    frequency: RecurringFrequency,
    timezone_name: str = "UTC",
    custom_interval_days: int = 1,
    interval: int = 1,
    weekdays: list[int] | None = None,
    day_of_month: int | None = None,
    month_of_year: int | None = None,
) -> datetime:
    """Compute the next scheduled UTC occurrence preserving local wall-clock rules."""
    tz = ZoneInfo(timezone_name)
    base_utc = current_utc if current_utc.tzinfo is not None else current_utc.replace(tzinfo=UTC)
    local_dt = base_utc.astimezone(tz)
    step = max(1, interval)

    if frequency == RecurringFrequency.DAILY:
        next_local = local_dt + timedelta(days=step)
    elif frequency == RecurringFrequency.WEEKLY:
        if weekdays:
            valid_days = sorted({d for d in weekdays if 0 <= d <= 6})
            if valid_days:
                for offset in range(1, 7 * step + 1):
                    cand = local_dt + timedelta(days=offset)
                    if cand.weekday() in valid_days:
                        return cand.astimezone(UTC)
        next_local = local_dt + timedelta(weeks=step)
    elif frequency == RecurringFrequency.BIWEEKLY:
        next_local = local_dt + timedelta(weeks=2 * step)
    elif frequency == RecurringFrequency.MONTHLY:
        next_local = _add_months_local(local_dt, 1 * step, anchor_day=day_of_month)
    elif frequency == RecurringFrequency.QUARTERLY:
        next_local = _add_months_local(local_dt, 3 * step, anchor_day=day_of_month)
    elif frequency == RecurringFrequency.HALF_YEARLY:
        next_local = _add_months_local(local_dt, 6 * step, anchor_day=day_of_month)
    elif frequency == RecurringFrequency.YEARLY:
        next_local = _add_months_local(local_dt, 12 * step, anchor_day=day_of_month)
        if month_of_year is not None and 1 <= month_of_year <= 12:
            max_d = monthrange(next_local.year, month_of_year)[1]
            d_val = min(day_of_month or next_local.day, max_d)
            next_local = next_local.replace(month=month_of_year, day=d_val)
    else:
        interval_days = max(1, custom_interval_days)
        next_local = local_dt + timedelta(days=interval_days)

    return next_local.astimezone(UTC)


def generate_occurrences_in_window(
    *,
    next_occurrence_utc: datetime,
    window_start_utc: datetime,
    window_end_utc: datetime,
    end_date_utc: datetime | None,
    frequency: RecurringFrequency,
    timezone_name: str = "UTC",
    custom_interval_days: int = 1,
    interval: int = 1,
    weekdays: list[int] | None = None,
    day_of_month: int | None = None,
    month_of_year: int | None = None,
    max_occurrences: int | None = None,
    generated_count: int = 0,
    limit: int = 200,
) -> list[datetime]:
    """Project upcoming occurrence UTC timestamps within [window_start_utc, window_end_utc)."""
    results: list[datetime] = []
    cursor = (
        next_occurrence_utc
        if next_occurrence_utc.tzinfo is not None
        else next_occurrence_utc.replace(tzinfo=UTC)
    )
    count_so_far = generated_count

    for _ in range(limit):
        if cursor >= window_end_utc:
            break
        if end_date_utc is not None and cursor > end_date_utc:
            break
        if max_occurrences is not None and count_so_far >= max_occurrences:
            break
        if cursor >= window_start_utc:
            results.append(cursor)
        count_so_far += 1
        nxt = compute_next_occurrence_utc(
            current_utc=cursor,
            frequency=frequency,
            timezone_name=timezone_name,
            custom_interval_days=custom_interval_days,
            interval=interval,
            weekdays=weekdays,
            day_of_month=day_of_month,
            month_of_year=month_of_year,
        )
        if nxt <= cursor:
            break
        cursor = nxt

    return results
