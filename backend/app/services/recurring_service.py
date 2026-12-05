from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from bson import ObjectId
from fastapi import status

from app.core.currency import get_currency_exponent
from app.core.exceptions import AppException
from app.repositories.recurring_repository import RecurringRepository
from app.schemas.recurring import (
    RecurringCalendarResponse,
    RecurringDashboardSummary,
    RecurringForecastResponse,
    RecurringOccurrencePublic,
    RecurringRuleCreate,
    RecurringRulePublic,
    RecurringRuleUpdate,
)
from app.utils.date_ranges import validate_timezone
from app.utils.recurrence import (
    RecurringFrequency,
    compute_next_occurrence_utc,
    generate_occurrences_in_window,
)


def _parse_oid(raw: str, label: str = "identifier") -> ObjectId:
    if not ObjectId.is_valid(raw):
        raise AppException(
            code="INVALID_ID",
            message=f"Invalid {label}",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return ObjectId(raw)


def _local_start_of_day_utc(d: date, tz_name: str) -> datetime:
    tz = ZoneInfo(tz_name)
    return datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=tz).astimezone(UTC)


def _local_end_of_day_utc(d: date, tz_name: str) -> datetime:
    tz = ZoneInfo(tz_name)
    return datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=tz).astimezone(UTC)


class RecurringService:
    """Unified recurring transactions, idempotent automation engine, calendar, and forecasting."""

    def __init__(self, repo: RecurringRepository) -> None:
        self._repo = repo

    def _to_rule_public(
        self,
        doc: dict[str, Any],
        cat_map: dict[ObjectId, dict[str, Any]],
        acct_map: dict[ObjectId, dict[str, Any]],
    ) -> RecurringRulePublic:
        cid = doc["category_id"]
        aid = doc["account_id"]
        c_doc = cat_map.get(cid)
        a_doc = acct_map.get(aid)
        currency = str(doc.get("currency", "USD")).upper()

        start_d = (
            date.fromisoformat(str(doc["start_date"]))
            if doc.get("start_date")
            else doc["next_occurrence"].date()
        )
        end_d = date.fromisoformat(str(doc["end_date"])) if doc.get("end_date") else None

        return RecurringRulePublic(
            id=str(doc["_id"]),
            title=str(doc["title"]),
            type=doc["type"],
            amount_minor=int(doc["amount_minor"]),
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            category_id=str(cid),
            category_name=str(c_doc.get("name", "Category")) if c_doc else "Category",
            category_color=str(c_doc.get("color", "#577A62")) if c_doc else "#577A62",
            account_id=str(aid),
            account_name=str(a_doc.get("name", "Account")) if a_doc else "Account",
            payment_method=doc.get("payment_method"),
            merchant=doc.get("merchant"),
            description=doc.get("description"),
            notes=doc.get("notes"),
            frequency=doc["frequency"],
            interval=int(doc.get("interval", 1)),
            custom_interval_days=int(doc.get("custom_interval_days", 30)),
            weekdays=list(doc.get("weekdays", [])),
            day_of_month=doc.get("day_of_month"),
            month_of_year=doc.get("month_of_year"),
            start_date=start_d,
            end_date=end_d,
            next_occurrence=doc["next_occurrence"],
            timezone=str(doc.get("timezone", "UTC")),
            max_occurrences=doc.get("max_occurrences"),
            generated_count=int(doc.get("generated_count", 0)),
            automation_mode=doc.get("automation_mode", "reminder_only"),
            reminder_days_before=int(doc.get("reminder_days_before", 1)),
            reminders_enabled=bool(doc.get("reminders_enabled", True)),
            status=doc.get("status", "active"),
            last_executed_at=doc.get("last_executed_at"),
            last_error=doc.get("last_error"),
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    def _to_occurrence_public(
        self, doc: dict[str, Any], *, is_forecast: bool = False
    ) -> RecurringOccurrencePublic:
        currency = str(doc.get("currency", "USD")).upper()
        return RecurringOccurrencePublic(
            id=str(doc["_id"]),
            recurring_id=str(doc["recurring_id"]),
            title=str(doc.get("title", "Recurring Transaction")),
            type=doc["type"],
            amount_minor=int(doc["amount_minor"]),
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            scheduled_for_utc=doc["scheduled_for_utc"],
            status=doc["status"],
            automation_mode=doc.get("automation_mode", "reminder_only"),
            transaction_id=str(doc["transaction_id"]) if doc.get("transaction_id") else None,
            retry_count=int(doc.get("retry_count", 0)),
            error_message=doc.get("error_message"),
            is_forecast=is_forecast,
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    async def create_rule(
        self, *, user_id: ObjectId, payload: RecurringRuleCreate
    ) -> RecurringRulePublic:
        validate_timezone(payload.timezone)
        cat_oid = _parse_oid(payload.category_id, "category_id")
        acct_oid = _parse_oid(payload.account_id, "account_id")

        cat_doc = await self._repo.find_category_for_user(user_id=user_id, category_id=cat_oid)
        if cat_doc is None or cat_doc.get("type") != payload.type:
            raise AppException(
                code="CATEGORY_NOT_FOUND",
                message="Valid matching category not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        acct_doc = await self._repo.find_account_for_user(user_id=user_id, account_id=acct_oid)
        if acct_doc is None:
            raise AppException(
                code="ACCOUNT_NOT_FOUND",
                message="Account not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        next_occ = _local_start_of_day_utc(payload.start_date, payload.timezone)
        now_utc = datetime.now(UTC)
        doc: dict[str, Any] = {
            "user_id": user_id,
            "title": payload.title,
            "type": payload.type,
            "amount_minor": payload.amount_minor,
            "currency": payload.currency,
            "category_id": cat_oid,
            "account_id": acct_oid,
            "payment_method": payload.payment_method,
            "merchant": payload.merchant,
            "description": payload.description,
            "notes": payload.notes,
            "frequency": payload.frequency,
            "interval": payload.interval,
            "custom_interval_days": payload.custom_interval_days,
            "weekdays": payload.weekdays,
            "day_of_month": payload.day_of_month or payload.start_date.day,
            "month_of_year": payload.month_of_year or payload.start_date.month,
            "start_date": payload.start_date.isoformat(),
            "end_date": payload.end_date.isoformat() if payload.end_date else None,
            "next_occurrence": next_occ,
            "timezone": payload.timezone,
            "max_occurrences": payload.max_occurrences,
            "generated_count": 0,
            "automation_mode": payload.automation_mode,
            "reminder_days_before": payload.reminder_days_before,
            "reminders_enabled": payload.reminders_enabled,
            "status": "active",
            "is_deleted": False,
            "created_at": now_utc,
            "updated_at": now_utc,
        }
        inserted = await self._repo.insert_rule(doc)
        return self._to_rule_public(inserted, {cat_oid: cat_doc}, {acct_oid: acct_doc})

    async def get_dashboard_summary(
        self,
        *,
        user_id: ObjectId,
        tx_type: str | None = None,
        status_filter: str | None = None,
    ) -> RecurringDashboardSummary:
        prefs = await self._repo.get_user_preferences(user_id)
        currency = prefs["default_currency"]
        docs = await self._repo.list_rules(
            user_id=user_id, tx_type=tx_type, status_filter=status_filter
        )
        cat_map = await self._repo.lookup_categories_map(
            user_id=user_id, category_ids=list({d["category_id"] for d in docs})
        )
        acct_map = await self._repo.lookup_accounts_map(
            user_id=user_id, account_ids=list({d["account_id"] for d in docs})
        )
        rules = [self._to_rule_public(d, cat_map, acct_map) for d in docs]

        occ_docs = await self._repo.list_occurrences(user_id=user_id, limit=50)
        recent_occurrences = [self._to_occurrence_public(o) for o in occ_docs]

        forecast = await self.get_forecast(user_id=user_id, horizon_days=30, currency=currency)

        return RecurringDashboardSummary(
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            active_count=sum(1 for r in rules if r.status == "active"),
            paused_count=sum(1 for r in rules if r.status == "paused"),
            due_count=sum(1 for o in recent_occurrences if o.status in {"due", "pending"}),
            failed_count=sum(1 for o in recent_occurrences if o.status == "failed"),
            upcoming_income_minor=forecast.expected_income_minor,
            upcoming_expenses_minor=forecast.expected_expenses_minor,
            rules=rules,
            recent_occurrences=recent_occurrences,
        )

    async def get_rule(self, *, user_id: ObjectId, recurring_id: str) -> RecurringRulePublic:
        oid = _parse_oid(recurring_id, "recurring_id")
        doc = await self._repo.find_rule_by_id(user_id=user_id, recurring_id=oid)
        if doc is None:
            raise AppException(
                code="RECURRING_NOT_FOUND",
                message="Recurring schedule not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        cat_map = await self._repo.lookup_categories_map(
            user_id=user_id, category_ids=[doc["category_id"]]
        )
        acct_map = await self._repo.lookup_accounts_map(
            user_id=user_id, account_ids=[doc["account_id"]]
        )
        return self._to_rule_public(doc, cat_map, acct_map)

    async def update_rule(
        self,
        *,
        user_id: ObjectId,
        recurring_id: str,
        payload: RecurringRuleUpdate,
    ) -> RecurringRulePublic:
        oid = _parse_oid(recurring_id, "recurring_id")
        existing = await self._repo.find_rule_by_id(user_id=user_id, recurring_id=oid)
        if existing is None:
            raise AppException(
                code="RECURRING_NOT_FOUND",
                message="Recurring schedule not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        data = payload.model_dump(exclude_unset=True)
        updates: dict[str, Any] = {}
        tz_name = str(data.get("timezone") or existing.get("timezone", "UTC"))
        if "timezone" in data and data["timezone"] is not None:
            validate_timezone(tz_name)
            updates["timezone"] = tz_name

        if "category_id" in data and data["category_id"] is not None:
            cid = ObjectId(data["category_id"])
            cat_doc = await self._repo.find_category_for_user(user_id=user_id, category_id=cid)
            if cat_doc is None or cat_doc.get("type") != existing["type"]:
                raise AppException(
                    code="CATEGORY_NOT_FOUND",
                    message="Valid matching category not found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            updates["category_id"] = cid

        if "account_id" in data and data["account_id"] is not None:
            aid = ObjectId(data["account_id"])
            acct_doc = await self._repo.find_account_for_user(user_id=user_id, account_id=aid)
            if acct_doc is None:
                raise AppException(
                    code="ACCOUNT_NOT_FOUND",
                    message="Account not found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            updates["account_id"] = aid

        if "next_occurrence_date" in data and data["next_occurrence_date"] is not None:
            updates["next_occurrence"] = _local_start_of_day_utc(
                data["next_occurrence_date"], tz_name
            )
        if "end_date" in data:
            updates["end_date"] = data["end_date"].isoformat() if data["end_date"] else None

        for field in (
            "title",
            "amount_minor",
            "payment_method",
            "merchant",
            "description",
            "notes",
            "frequency",
            "interval",
            "custom_interval_days",
            "weekdays",
            "day_of_month",
            "month_of_year",
            "max_occurrences",
            "automation_mode",
            "reminder_days_before",
            "reminders_enabled",
        ):
            if field in data:
                updates[field] = data[field]

        updates["updated_at"] = datetime.now(UTC)
        updated = await self._repo.update_rule(user_id=user_id, recurring_id=oid, updates=updates)
        assert updated is not None
        cat_map = await self._repo.lookup_categories_map(
            user_id=user_id, category_ids=[updated["category_id"]]
        )
        acct_map = await self._repo.lookup_accounts_map(
            user_id=user_id, account_ids=[updated["account_id"]]
        )
        return self._to_rule_public(updated, cat_map, acct_map)

    async def set_rule_status(
        self,
        *,
        user_id: ObjectId,
        recurring_id: str,
        new_status: str,
        soft_delete: bool = False,
    ) -> RecurringRulePublic:
        oid = _parse_oid(recurring_id, "recurring_id")
        now_utc = datetime.now(UTC)
        updates: dict[str, Any] = {"status": new_status, "updated_at": now_utc}
        if soft_delete:
            updates["is_deleted"] = True
        updated = await self._repo.update_rule(user_id=user_id, recurring_id=oid, updates=updates)
        if updated is None:
            raise AppException(
                code="RECURRING_NOT_FOUND",
                message="Recurring schedule not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        cat_map = await self._repo.lookup_categories_map(
            user_id=user_id, category_ids=[updated["category_id"]]
        )
        acct_map = await self._repo.lookup_accounts_map(
            user_id=user_id, account_ids=[updated["account_id"]]
        )
        return self._to_rule_public(updated, cat_map, acct_map)

    async def skip_next_occurrence(
        self, *, user_id: ObjectId, recurring_id: str
    ) -> RecurringRulePublic:
        oid = _parse_oid(recurring_id, "recurring_id")
        doc = await self._repo.find_rule_by_id(user_id=user_id, recurring_id=oid)
        if doc is None:
            raise AppException(
                code="RECURRING_NOT_FOUND",
                message="Recurring schedule not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        now_utc = datetime.now(UTC)
        scheduled_for = doc["next_occurrence"]

        occ, _ = await self._repo.upsert_occurrence_idempotent(
            {
                "user_id": user_id,
                "recurring_id": oid,
                "title": doc["title"],
                "type": doc["type"],
                "amount_minor": doc["amount_minor"],
                "currency": doc["currency"],
                "scheduled_for_utc": scheduled_for,
                "status": "skipped",
                "automation_mode": doc.get("automation_mode", "reminder_only"),
                "retry_count": 0,
                "created_at": now_utc,
                "updated_at": now_utc,
            }
        )
        if occ["status"] != "skipped":
            await self._repo.update_occurrence(
                occurrence_id=occ["_id"], updates={"status": "skipped", "updated_at": now_utc}
            )

        nxt = compute_next_occurrence_utc(
            current_utc=scheduled_for,
            frequency=RecurringFrequency(doc["frequency"]),
            timezone_name=str(doc.get("timezone", "UTC")),
            custom_interval_days=int(doc.get("custom_interval_days", 30)),
            interval=int(doc.get("interval", 1)),
            weekdays=list(doc.get("weekdays", [])),
            day_of_month=doc.get("day_of_month"),
            month_of_year=doc.get("month_of_year"),
        )
        updated = await self._repo.update_rule(
            user_id=user_id,
            recurring_id=oid,
            updates={"next_occurrence": nxt, "updated_at": now_utc},
        )
        assert updated is not None
        cat_map = await self._repo.lookup_categories_map(
            user_id=user_id, category_ids=[updated["category_id"]]
        )
        acct_map = await self._repo.lookup_accounts_map(
            user_id=user_id, account_ids=[updated["account_id"]]
        )
        return self._to_rule_public(updated, cat_map, acct_map)

    async def get_history(
        self, *, user_id: ObjectId, recurring_id: str | None = None
    ) -> list[RecurringOccurrencePublic]:
        rid = _parse_oid(recurring_id, "recurring_id") if recurring_id else None
        docs = await self._repo.list_occurrences(user_id=user_id, recurring_id=rid, limit=200)
        return [self._to_occurrence_public(d) for d in docs]

    async def get_forecast(
        self,
        *,
        user_id: ObjectId,
        horizon_days: int = 30,
        currency: str | None = None,
    ) -> RecurringForecastResponse:
        prefs = await self._repo.get_user_preferences(user_id)
        target_currency = (currency or prefs["default_currency"]).upper()
        now_utc = datetime.now(UTC)
        window_end = now_utc + timedelta(days=horizon_days)

        rules = await self._repo.list_rules(user_id=user_id, status_filter="active")
        expected_inc = 0
        expected_exp = 0
        items: list[RecurringOccurrencePublic] = []

        for rule in rules:
            if str(rule.get("currency", "")).upper() != target_currency:
                continue
            tz_name = str(rule.get("timezone", "UTC"))
            end_utc = (
                _local_end_of_day_utc(date.fromisoformat(str(rule["end_date"])), tz_name)
                if rule.get("end_date")
                else None
            )
            dates = generate_occurrences_in_window(
                next_occurrence_utc=rule["next_occurrence"],
                window_start_utc=now_utc,
                window_end_utc=window_end,
                end_date_utc=end_utc,
                frequency=RecurringFrequency(rule["frequency"]),
                timezone_name=tz_name,
                custom_interval_days=int(rule.get("custom_interval_days", 30)),
                interval=int(rule.get("interval", 1)),
                weekdays=list(rule.get("weekdays", [])),
                day_of_month=rule.get("day_of_month"),
                month_of_year=rule.get("month_of_year"),
                max_occurrences=rule.get("max_occurrences"),
                generated_count=int(rule.get("generated_count", 0)),
            )
            for dt in dates:
                amt = int(rule["amount_minor"])
                if rule["type"] == "income":
                    expected_inc += amt
                else:
                    expected_exp += amt
                items.append(
                    RecurringOccurrencePublic(
                        id=f"forecast-{rule['_id']}-{int(dt.timestamp())}",
                        recurring_id=str(rule["_id"]),
                        title=str(rule["title"]),
                        type=rule["type"],
                        amount_minor=amt,
                        currency=target_currency,
                        minor_unit_exponent=get_currency_exponent(target_currency),
                        scheduled_for_utc=dt,
                        status="scheduled",
                        automation_mode=rule.get("automation_mode", "reminder_only"),
                        is_forecast=True,
                        created_at=now_utc,
                        updated_at=now_utc,
                    )
                )

        items.sort(key=lambda x: x.scheduled_for_utc)
        return RecurringForecastResponse(
            currency=target_currency,
            minor_unit_exponent=get_currency_exponent(target_currency),
            horizon_days=horizon_days,
            expected_income_minor=expected_inc,
            expected_expenses_minor=expected_exp,
            expected_net_cash_flow_minor=expected_inc - expected_exp,
            is_estimate=True,
            disclaimer=(
                "Projected figures are estimates derived from active recurring rules "
                "and are excluded from confirmed account balances."
            ),
            upcoming_items=items,
        )

    async def get_calendar(
        self,
        *,
        user_id: ObjectId,
        start_date: date,
        end_date: date,
    ) -> RecurringCalendarResponse:
        prefs = await self._repo.get_user_preferences(user_id)
        tz_name = prefs["timezone"]
        start_utc = _local_start_of_day_utc(start_date, tz_name)
        end_utc = _local_end_of_day_utc(end_date, tz_name)

        recorded_docs = await self._repo.list_occurrences(user_id=user_id, limit=500)
        recorded_keys: set[tuple[str, int]] = set()
        calendar_items: list[RecurringOccurrencePublic] = []

        for d in recorded_docs:
            sched: datetime = d["scheduled_for_utc"]
            if sched.tzinfo is None:
                sched = sched.replace(tzinfo=UTC)
            if start_utc <= sched <= end_utc:
                recorded_keys.add((str(d["recurring_id"]), int(sched.timestamp())))
                calendar_items.append(self._to_occurrence_public(d, is_forecast=False))

        active_rules = await self._repo.list_rules(user_id=user_id, status_filter="active")
        now_utc = datetime.now(UTC)
        for rule in active_rules:
            r_tz = str(rule.get("timezone", "UTC"))
            r_end_utc = (
                _local_end_of_day_utc(date.fromisoformat(str(rule["end_date"])), r_tz)
                if rule.get("end_date")
                else None
            )
            projected = generate_occurrences_in_window(
                next_occurrence_utc=rule["next_occurrence"],
                window_start_utc=start_utc,
                window_end_utc=end_utc + timedelta(seconds=1),
                end_date_utc=r_end_utc,
                frequency=RecurringFrequency(rule["frequency"]),
                timezone_name=r_tz,
                custom_interval_days=int(rule.get("custom_interval_days", 30)),
                interval=int(rule.get("interval", 1)),
                weekdays=list(rule.get("weekdays", [])),
                day_of_month=rule.get("day_of_month"),
                month_of_year=rule.get("month_of_year"),
                max_occurrences=rule.get("max_occurrences"),
                generated_count=int(rule.get("generated_count", 0)),
            )
            for dt in projected:
                key = (str(rule["_id"]), int(dt.timestamp()))
                if key in recorded_keys:
                    continue
                curr = str(rule.get("currency", "USD")).upper()
                calendar_items.append(
                    RecurringOccurrencePublic(
                        id=f"proj-{rule['_id']}-{int(dt.timestamp())}",
                        recurring_id=str(rule["_id"]),
                        title=str(rule["title"]),
                        type=rule["type"],
                        amount_minor=int(rule["amount_minor"]),
                        currency=curr,
                        minor_unit_exponent=get_currency_exponent(curr),
                        scheduled_for_utc=dt,
                        status="scheduled",
                        automation_mode=rule.get("automation_mode", "reminder_only"),
                        is_forecast=True,
                        created_at=now_utc,
                        updated_at=now_utc,
                    )
                )

        calendar_items.sort(key=lambda i: i.scheduled_for_utc)
        return RecurringCalendarResponse(
            start_date=start_date, end_date=end_date, items=calendar_items
        )

    async def process_due_automations(
        self, *, now_utc: datetime | None = None, batch_limit: int = 50
    ) -> dict[str, int]:
        """Atomically claim and execute due recurring rules with idempotency and retries."""
        ref_utc = now_utc or datetime.now(UTC)
        stats = {"processed": 0, "posted": 0, "drafted": 0, "reminded": 0, "failed": 0}

        for _ in range(batch_limit):
            rule = await self._repo.claim_due_rule(now_utc=ref_utc)
            if rule is None:
                break

            rid = rule["_id"]
            uid = rule["user_id"]
            scheduled_for: datetime = rule["next_occurrence"]
            if scheduled_for.tzinfo is None:
                scheduled_for = scheduled_for.replace(tzinfo=UTC)
            mode = str(rule.get("automation_mode", "reminder_only"))

            occ_doc, _ = await self._repo.upsert_occurrence_idempotent(
                {
                    "user_id": uid,
                    "recurring_id": rid,
                    "title": rule["title"],
                    "type": rule["type"],
                    "amount_minor": int(rule["amount_minor"]),
                    "currency": str(rule["currency"]).upper(),
                    "scheduled_for_utc": scheduled_for,
                    "status": "due",
                    "automation_mode": mode,
                    "retry_count": 0,
                    "created_at": ref_utc,
                    "updated_at": ref_utc,
                }
            )

            try:
                tx_id: ObjectId | None = None
                new_occ_status = "due"
                if mode == "scheduled_draft":
                    tx_id, _ = await self._repo.insert_transaction_idempotent(
                        {
                            "user_id": uid,
                            "type": rule["type"],
                            "status": "pending",
                            "is_deleted": False,
                            "title": rule["title"],
                            "amount_minor": int(rule["amount_minor"]),
                            "currency": str(rule["currency"]).upper(),
                            "category_id": rule["category_id"],
                            "account_id": rule["account_id"],
                            "payment_method": rule.get("payment_method"),
                            "merchant": rule.get("merchant"),
                            "description": rule.get("description"),
                            "notes": rule.get("notes"),
                            "recurring_source_id": rid,
                            "scheduled_for_utc": scheduled_for,
                            "occurred_at": scheduled_for,
                            "created_at": ref_utc,
                            "updated_at": ref_utc,
                        }
                    )
                    new_occ_status = "pending"
                    stats["drafted"] += 1
                elif mode == "auto_post":
                    tx_id, _ = await self._repo.insert_transaction_idempotent(
                        {
                            "user_id": uid,
                            "type": rule["type"],
                            "status": "posted",
                            "is_deleted": False,
                            "title": rule["title"],
                            "amount_minor": int(rule["amount_minor"]),
                            "currency": str(rule["currency"]).upper(),
                            "category_id": rule["category_id"],
                            "account_id": rule["account_id"],
                            "payment_method": rule.get("payment_method"),
                            "merchant": rule.get("merchant"),
                            "description": rule.get("description"),
                            "notes": rule.get("notes"),
                            "recurring_source_id": rid,
                            "scheduled_for_utc": scheduled_for,
                            "occurred_at": scheduled_for,
                            "created_at": ref_utc,
                            "updated_at": ref_utc,
                        }
                    )
                    new_occ_status = "posted"
                    stats["posted"] += 1
                else:
                    stats["reminded"] += 1

                await self._repo.update_occurrence(
                    occurrence_id=occ_doc["_id"],
                    updates={
                        "status": new_occ_status,
                        "transaction_id": tx_id,
                        "updated_at": ref_utc,
                    },
                )

                if bool(rule.get("reminders_enabled", True)):
                    await self._repo.create_notification_if_new(
                        {
                            "user_id": uid,
                            "recurring_id": rid,
                            "scheduled_for_utc": scheduled_for,
                            "event_type": "on_due",
                            "title": f"Recurring {rule['type']}: {rule['title']}",
                            "delivery_status": "delivered",
                            "created_at": ref_utc,
                        }
                    )

                tz_name = str(rule.get("timezone", "UTC"))
                nxt = compute_next_occurrence_utc(
                    current_utc=scheduled_for,
                    frequency=RecurringFrequency(rule["frequency"]),
                    timezone_name=tz_name,
                    custom_interval_days=int(rule.get("custom_interval_days", 30)),
                    interval=int(rule.get("interval", 1)),
                    weekdays=list(rule.get("weekdays", [])),
                    day_of_month=rule.get("day_of_month"),
                    month_of_year=rule.get("month_of_year"),
                )
                new_count = int(rule.get("generated_count", 0)) + 1
                max_occ = rule.get("max_occurrences")
                end_d = date.fromisoformat(str(rule["end_date"])) if rule.get("end_date") else None
                next_status = "active"
                if (max_occ is not None and new_count >= int(max_occ)) or (
                    end_d is not None and nxt > _local_end_of_day_utc(end_d, tz_name)
                ):
                    next_status = "ended"

                await self._repo.record_job_execution(
                    {
                        "user_id": uid,
                        "recurring_id": rid,
                        "scheduled_for_utc": scheduled_for,
                        "status": "completed",
                        "retry_count": int(occ_doc.get("retry_count", 0)),
                        "updated_at": ref_utc,
                    }
                )
                await self._repo.release_rule_claim(
                    recurring_id=rid,
                    updates={
                        "next_occurrence": nxt,
                        "generated_count": new_count,
                        "status": next_status,
                        "last_executed_at": ref_utc,
                        "last_error": None,
                        "updated_at": ref_utc,
                    },
                )
                stats["processed"] += 1
            except Exception as exc:
                retries = int(occ_doc.get("retry_count", 0)) + 1
                failed_status = "failed" if retries >= 3 else "due"
                await self._repo.update_occurrence(
                    occurrence_id=occ_doc["_id"],
                    updates={
                        "status": failed_status,
                        "retry_count": retries,
                        "error_message": str(exc)[:300],
                        "updated_at": ref_utc,
                    },
                )
                await self._repo.record_job_execution(
                    {
                        "user_id": uid,
                        "recurring_id": rid,
                        "scheduled_for_utc": scheduled_for,
                        "status": failed_status,
                        "retry_count": retries,
                        "error_message": str(exc)[:300],
                        "updated_at": ref_utc,
                    }
                )
                await self._repo.release_rule_claim(
                    recurring_id=rid,
                    updates={"last_error": str(exc)[:300], "updated_at": ref_utc},
                )
                stats["failed"] += 1

        return stats
