from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from math import ceil
from typing import Any
from zoneinfo import ZoneInfo

from bson import ObjectId
from fastapi import status

from app.core.currency import get_currency_exponent
from app.core.exceptions import AppException
from app.repositories.income_repository import IncomeRepository
from app.schemas.income import (
    IncomeAccountOption,
    IncomeAnalyticsResponse,
    IncomeCategoryBreakdown,
    IncomeCategoryCreate,
    IncomeCategoryPublic,
    IncomeCategoryUpdate,
    IncomeCreate,
    IncomeListResponse,
    IncomePublic,
    IncomeSeriesPoint,
    IncomeSummaryResponse,
    IncomeUpdate,
    RecurringIncomeCreate,
    RecurringIncomePublic,
    RecurringIncomeUpdate,
)
from app.utils.recurrence import RecurringFrequency, compute_next_occurrence_utc


def _parse_oid(raw_id: str, label: str = "ID") -> ObjectId:
    if not ObjectId.is_valid(raw_id):
        raise AppException(
            code="INVALID_ID",
            message=f"Invalid {label} format",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return ObjectId(raw_id)


def _round_percent(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    ratio = (Decimal(numerator) * Decimal(100)) / Decimal(denominator)
    return float(ratio.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


class IncomeService:
    """Business logic for income transactions, categories, analytics, and recurring schedules."""

    def __init__(self, repo: IncomeRepository) -> None:
        self._repo = repo

    async def _lookup_maps(
        self, user_id: ObjectId
    ) -> tuple[dict[ObjectId, dict[str, Any]], dict[ObjectId, dict[str, Any]]]:
        cats = await self._repo.list_income_categories(user_id)
        accts = await self._repo.list_active_accounts(user_id)
        return ({c["_id"]: c for c in cats}, {a["_id"]: a for a in accts})

    def _to_income_public(
        self,
        doc: dict[str, Any],
        cat_map: dict[ObjectId, dict[str, Any]],
        acct_map: dict[ObjectId, dict[str, Any]],
    ) -> IncomePublic:
        cat_oid = doc.get("category_id")
        acct_oid = doc["account_id"]
        cat_doc = cat_map.get(cat_oid) if cat_oid else None
        acct_doc = acct_map.get(acct_oid)
        currency = str(doc.get("currency", "USD")).upper()
        return IncomePublic(
            id=str(doc["_id"]),
            title=str(doc["title"]),
            amount_minor=int(doc["amount_minor"]),
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            category_id=str(cat_oid) if cat_oid else None,
            category_name=str(cat_doc["name"]) if cat_doc else "Uncategorized",
            category_color=str(cat_doc.get("color", "#548466")) if cat_doc else "#548466",
            account_id=str(acct_oid),
            account_name=str(acct_doc["name"]) if acct_doc else "Account",
            payment_method=doc.get("payment_method", "bank_transfer"),
            occurred_at=doc["occurred_at"],
            description=doc.get("description"),
            notes=doc.get("notes"),
            reference_number=doc.get("reference_number"),
            attachment_name=doc.get("attachment_name"),
            status=doc.get("status", "posted"),
            is_refund=bool(doc.get("is_refund", False)),
            recurring_source_id=(
                str(doc["recurring_source_id"]) if doc.get("recurring_source_id") else None
            ),
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    async def list_accounts(self, user_id: ObjectId) -> list[IncomeAccountOption]:
        prefs = await self._repo.get_user_preferences(user_id)
        await self._repo.ensure_default_account(user_id, prefs["default_currency"])
        accts = await self._repo.list_active_accounts(user_id)
        return [
            IncomeAccountOption(
                id=str(a["_id"]),
                name=str(a["name"]),
                account_type=str(a.get("account_type", "checking")),
                currency=str(a.get("currency", "USD")).upper(),
                minor_unit_exponent=get_currency_exponent(str(a.get("currency", "USD"))),
            )
            for a in accts
        ]

    async def list_categories(self, user_id: ObjectId) -> list[IncomeCategoryPublic]:
        await self._repo.ensure_default_income_categories(user_id)
        docs = await self._repo.list_income_categories(user_id)
        return [
            IncomeCategoryPublic(
                id=str(d["_id"]),
                name=str(d["name"]),
                description=d.get("description"),
                icon=str(d.get("icon", "wallet")),
                color=str(d.get("color", "#548466")),
                is_active=bool(d.get("is_active", True)),
                is_system=bool(d.get("is_system", False)),
                created_at=d["created_at"],
            )
            for d in docs
        ]

    async def create_category(
        self, *, user_id: ObjectId, payload: IncomeCategoryCreate
    ) -> IncomeCategoryPublic:
        await self._repo.ensure_default_income_categories(user_id)
        existing = await self._repo.find_income_category_by_name(
            user_id=user_id, name=payload.name
        )
        if existing is not None:
            raise AppException(
                code="DUPLICATE_CATEGORY",
                message="An income category with this name already exists",
                status_code=status.HTTP_409_CONFLICT,
            )

        doc = await self._repo.create_income_category(
            user_id=user_id,
            name=payload.name,
            description=payload.description,
            icon=payload.icon,
            color=payload.color,
            is_active=payload.is_active,
        )
        return IncomeCategoryPublic(
            id=str(doc["_id"]),
            name=str(doc["name"]),
            description=doc.get("description"),
            icon=str(doc["icon"]),
            color=str(doc["color"]),
            is_active=bool(doc["is_active"]),
            is_system=False,
            created_at=doc["created_at"],
        )

    async def update_category(
        self, *, user_id: ObjectId, category_id: str, payload: IncomeCategoryUpdate
    ) -> IncomeCategoryPublic:
        cat_oid = _parse_oid(category_id, "category_id")
        updates: dict[str, Any] = {}
        if payload.name is not None:
            existing = await self._repo.find_income_category_by_name(
                user_id=user_id, name=payload.name
            )
            if existing is not None and existing["_id"] != cat_oid:
                raise AppException(
                    code="DUPLICATE_CATEGORY",
                    message="An income category with this name already exists",
                    status_code=status.HTTP_409_CONFLICT,
                )
            updates["name"] = payload.name.strip()
            updates["name_normalized"] = payload.name.strip().lower()
        if payload.description is not None:
            updates["description"] = payload.description
        if payload.icon is not None:
            updates["icon"] = payload.icon
        if payload.color is not None:
            updates["color"] = payload.color
        if payload.is_active is not None:
            updates["is_active"] = payload.is_active

        updated = await self._repo.update_income_category(
            user_id=user_id, category_id=cat_oid, updates=updates
        )
        if updated is None:
            raise AppException(
                code="CATEGORY_NOT_FOUND",
                message="Income category not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return IncomeCategoryPublic(
            id=str(updated["_id"]),
            name=str(updated["name"]),
            description=updated.get("description"),
            icon=str(updated.get("icon", "wallet")),
            color=str(updated.get("color", "#548466")),
            is_active=bool(updated.get("is_active", True)),
            is_system=bool(updated.get("is_system", False)),
            created_at=updated["created_at"],
        )

    async def delete_category(self, *, user_id: ObjectId, category_id: str) -> None:
        cat_oid = _parse_oid(category_id, "category_id")
        cat = await self._repo.find_income_category(user_id=user_id, category_id=cat_oid)
        if cat is None:
            raise AppException(
                code="CATEGORY_NOT_FOUND",
                message="Income category not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if await self._repo.category_in_use(user_id=user_id, category_id=cat_oid):
            raise AppException(
                code="CATEGORY_IN_USE",
                message="Category is referenced by existing transactions or recurring rules",
                status_code=status.HTTP_409_CONFLICT,
            )
        await self._repo.soft_delete_income_category(user_id=user_id, category_id=cat_oid)

    async def create_income(self, *, user_id: ObjectId, payload: IncomeCreate) -> IncomePublic:
        cat_oid = _parse_oid(payload.category_id, "category_id")
        acct_oid = _parse_oid(payload.account_id, "account_id")

        cat_doc = await self._repo.find_income_category(user_id=user_id, category_id=cat_oid)
        if cat_doc is None or not bool(cat_doc.get("is_active", True)):
            raise AppException(
                code="INVALID_CATEGORY",
                message="Valid active income category is required",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        acct_doc = await self._repo.find_account(user_id=user_id, account_id=acct_oid)
        if acct_doc is None:
            raise AppException(
                code="INVALID_ACCOUNT",
                message="Valid active account is required",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        acct_currency = str(acct_doc.get("currency", "USD")).upper()
        if payload.currency and payload.currency != acct_currency:
            raise AppException(
                code="CURRENCY_MISMATCH",
                message=f"Income currency must match account currency ({acct_currency})",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        now = datetime.now(UTC)
        is_refund = str(cat_doc.get("name_normalized", "")) == "refund"
        doc = {
            "user_id": user_id,
            "type": "income",
            "status": "posted",
            "is_refund": is_refund,
            "is_deleted": False,
            "deleted_at": None,
            "title": payload.title.strip(),
            "amount_minor": payload.amount_minor,
            "currency": acct_currency,
            "category_id": cat_oid,
            "account_id": acct_oid,
            "payment_method": payload.payment_method,
            "occurred_at": _ensure_utc(payload.occurred_at),
            "description": payload.description,
            "notes": payload.notes,
            "reference_number": payload.reference_number,
            "attachment_name": payload.attachment_name,
            "recurring_source_id": None,
            "scheduled_for_utc": None,
            "created_at": now,
            "updated_at": now,
        }
        created = await self._repo.create_income(doc)
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_income_public(created, cat_map, acct_map)

    async def get_income(self, *, user_id: ObjectId, income_id: str) -> IncomePublic:
        oid = _parse_oid(income_id, "income_id")
        doc = await self._repo.find_income_by_id(user_id=user_id, income_id=oid)
        if doc is None:
            raise AppException(
                code="INCOME_NOT_FOUND",
                message="Income transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_income_public(doc, cat_map, acct_map)

    async def update_income(
        self, *, user_id: ObjectId, income_id: str, payload: IncomeUpdate
    ) -> IncomePublic:
        oid = _parse_oid(income_id, "income_id")
        if await self._repo.find_income_by_id(user_id=user_id, income_id=oid) is None:
            raise AppException(
                code="INCOME_NOT_FOUND",
                message="Income transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        updates: dict[str, Any] = {}
        if payload.title is not None:
            updates["title"] = payload.title.strip()
        if payload.amount_minor is not None:
            updates["amount_minor"] = payload.amount_minor
        if payload.category_id is not None:
            cat_oid = _parse_oid(payload.category_id, "category_id")
            cat_doc = await self._repo.find_income_category(user_id=user_id, category_id=cat_oid)
            if cat_doc is None:
                raise AppException(
                    code="INVALID_CATEGORY",
                    message="Valid income category is required",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            updates["category_id"] = cat_oid
            updates["is_refund"] = str(cat_doc.get("name_normalized", "")) == "refund"
        if payload.account_id is not None:
            acct_oid = _parse_oid(payload.account_id, "account_id")
            acct_doc = await self._repo.find_account(user_id=user_id, account_id=acct_oid)
            if acct_doc is None:
                raise AppException(
                    code="INVALID_ACCOUNT",
                    message="Valid account is required",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            updates["account_id"] = acct_oid
            updates["currency"] = str(acct_doc.get("currency", "USD")).upper()
        if payload.payment_method is not None:
            updates["payment_method"] = payload.payment_method
        if payload.occurred_at is not None:
            updates["occurred_at"] = _ensure_utc(payload.occurred_at)
        if payload.description is not None:
            updates["description"] = payload.description
        if payload.notes is not None:
            updates["notes"] = payload.notes
        if payload.reference_number is not None:
            updates["reference_number"] = payload.reference_number
        if payload.attachment_name is not None:
            updates["attachment_name"] = payload.attachment_name

        updated = await self._repo.update_income(user_id=user_id, income_id=oid, updates=updates)
        if updated is None:
            raise AppException(
                code="INCOME_NOT_FOUND",
                message="Income transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_income_public(updated, cat_map, acct_map)

    async def delete_income(self, *, user_id: ObjectId, income_id: str) -> None:
        oid = _parse_oid(income_id, "income_id")
        deleted = await self._repo.soft_delete_income(user_id=user_id, income_id=oid)
        if not deleted:
            raise AppException(
                code="INCOME_NOT_FOUND",
                message="Income transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    async def list_income(
        self,
        *,
        user_id: ObjectId,
        q: str | None = None,
        category_id: str | None = None,
        account_id: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        min_amount_minor: int | None = None,
        max_amount_minor: int | None = None,
        sort_by: str = "occurred_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> IncomeListResponse:
        prefs = await self._repo.get_user_preferences(user_id)
        tz = ZoneInfo(prefs["timezone"])

        cat_oid = _parse_oid(category_id, "category_id") if category_id else None
        acct_oid = _parse_oid(account_id, "account_id") if account_id else None

        start_utc: datetime | None = None
        end_utc: datetime | None = None
        if start_date is not None:
            start_utc = datetime(
                start_date.year, start_date.month, start_date.day, 0, 0, 0, tzinfo=tz
            ).astimezone(UTC)
        if end_date is not None:
            next_day = end_date + timedelta(days=1)
            end_utc = datetime(
                next_day.year, next_day.month, next_day.day, 0, 0, 0, tzinfo=tz
            ).astimezone(UTC)

        docs, total = await self._repo.list_income(
            user_id=user_id,
            q=q,
            category_id=cat_oid,
            account_id=acct_oid,
            start_utc=start_utc,
            end_utc=end_utc,
            min_amount_minor=min_amount_minor,
            max_amount_minor=max_amount_minor,
            sort_by=sort_by,
            sort_order=-1 if sort_order == "desc" else 1,
            page=page,
            page_size=page_size,
        )
        cat_map, acct_map = await self._lookup_maps(user_id)
        items = [self._to_income_public(d, cat_map, acct_map) for d in docs]
        total_pages = max(1, ceil(total / page_size)) if total > 0 else 1
        return IncomeListResponse(
            items=items,
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=total_pages,
        )

    async def get_summary(
        self, *, user_id: ObjectId, now_utc: datetime | None = None
    ) -> IncomeSummaryResponse:
        prefs = await self._repo.get_user_preferences(user_id)
        currency = prefs["default_currency"]
        tz = ZoneInfo(prefs["timezone"])
        ref_utc = _ensure_utc(now_utc or datetime.now(UTC))
        local_now = ref_utc.astimezone(tz)

        cur_ym = f"{local_now.year:04d}-{local_now.month:02d}"
        prev_y, prev_m = (
            (local_now.year - 1, 12)
            if local_now.month == 1
            else (local_now.year, local_now.month - 1)
        )
        prev_ym = f"{prev_y:04d}-{prev_m:02d}"

        rows = await self._repo.list_all_posted_income_for_summary(
            user_id=user_id, currency=currency
        )
        cat_map, _ = await self._lookup_maps(user_id)

        total_income = 0
        refunds = 0
        cur_month_income = 0
        prev_month_income = 0
        months_seen: set[str] = set()
        by_category: dict[ObjectId | None, int] = {}

        for row in rows:
            amt = int(row["amount_minor"])
            if bool(row.get("is_refund", False)):
                refunds += amt
                continue

            total_income += amt
            occ = _ensure_utc(row["occurred_at"]).astimezone(tz)
            ym = f"{occ.year:04d}-{occ.month:02d}"
            months_seen.add(ym)
            if ym == cur_ym:
                cur_month_income += amt
            elif ym == prev_ym:
                prev_month_income += amt

            cat_id = row.get("category_id")
            by_category[cat_id] = by_category.get(cat_id, 0) + amt

        avg_monthly = total_income // len(months_seen) if months_seen else 0

        highest_source: str | None = None
        highest_amount = 0
        if by_category:
            top_cat_id, highest_amount = max(by_category.items(), key=lambda kv: kv[1])
            cat_doc = cat_map.get(top_cat_id) if top_cat_id else None
            highest_source = str(cat_doc["name"]) if cat_doc else "Uncategorized"

        growth: float | None = None
        if prev_month_income > 0:
            delta = cur_month_income - prev_month_income
            pct = (Decimal(delta) * Decimal(100)) / Decimal(prev_month_income)
            growth = float(pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))

        return IncomeSummaryResponse(
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            total_income_minor=total_income,
            refunds_minor=refunds,
            current_month_income_minor=cur_month_income,
            previous_month_income_minor=prev_month_income,
            average_monthly_income_minor=avg_monthly,
            highest_income_source=highest_source,
            highest_income_source_minor=highest_amount,
            income_growth_percent=growth,
        )

    async def get_analytics(self, *, user_id: ObjectId) -> IncomeAnalyticsResponse:
        prefs = await self._repo.get_user_preferences(user_id)
        currency = prefs["default_currency"]
        tz = ZoneInfo(prefs["timezone"])

        rows = await self._repo.list_all_posted_income_for_summary(
            user_id=user_id, currency=currency
        )
        cat_map, _ = await self._lookup_maps(user_id)

        monthly_totals: dict[str, int] = {}
        yearly_totals: dict[str, int] = {}
        cat_totals: dict[ObjectId | None, int] = {}
        total_ordinary = 0

        for row in rows:
            if bool(row.get("is_refund", False)):
                continue
            amt = int(row["amount_minor"])
            occ = _ensure_utc(row["occurred_at"]).astimezone(tz)
            ym = f"{occ.year:04d}-{occ.month:02d}"
            yr = f"{occ.year:04d}"
            monthly_totals[ym] = monthly_totals.get(ym, 0) + amt
            yearly_totals[yr] = yearly_totals.get(yr, 0) + amt
            cid = row.get("category_id")
            cat_totals[cid] = cat_totals.get(cid, 0) + amt
            total_ordinary += amt

        monthly_series = [
            IncomeSeriesPoint(bucket=k, label=k, amount_minor=v)
            for k, v in sorted(monthly_totals.items())[-12:]
        ]
        yearly_series = [
            IncomeSeriesPoint(bucket=k, label=k, amount_minor=v)
            for k, v in sorted(yearly_totals.items())
        ]
        category_distribution = [
            IncomeCategoryBreakdown(
                category_id=str(cid) if cid else None,
                category_name=(
                    str(cat_map[cid]["name"]) if cid and cid in cat_map else "Uncategorized"
                ),
                color=(
                    str(cat_map[cid].get("color", "#548466"))
                    if cid and cid in cat_map
                    else "#548466"
                ),
                amount_minor=amt,
                percentage=_round_percent(amt, total_ordinary),
            )
            for cid, amt in sorted(cat_totals.items(), key=lambda kv: kv[1], reverse=True)
        ]

        return IncomeAnalyticsResponse(
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            monthly_series=monthly_series,
            yearly_series=yearly_series,
            category_distribution=category_distribution,
        )

    def _to_recurring_public(
        self,
        doc: dict[str, Any],
        cat_map: dict[ObjectId, dict[str, Any]],
        acct_map: dict[ObjectId, dict[str, Any]],
    ) -> RecurringIncomePublic:
        cat_oid = doc["category_id"]
        acct_oid = doc["account_id"]
        currency = str(doc.get("currency", "USD")).upper()
        return RecurringIncomePublic(
            id=str(doc["_id"]),
            title=str(doc["title"]),
            amount_minor=int(doc["amount_minor"]),
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            category_id=str(cat_oid),
            category_name=str(cat_map[cat_oid]["name"]) if cat_oid in cat_map else "Category",
            account_id=str(acct_oid),
            account_name=str(acct_map[acct_oid]["name"]) if acct_oid in acct_map else "Account",
            payment_method=doc.get("payment_method", "bank_transfer"),
            frequency=RecurringFrequency(str(doc["frequency"])),
            custom_interval_days=int(doc.get("custom_interval_days", 1)),
            start_date=doc["start_date"],
            next_occurrence=doc["next_occurrence"],
            end_date=doc.get("end_date"),
            is_active=bool(doc.get("is_active", True)),
            description=doc.get("description"),
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    async def create_recurring(
        self, *, user_id: ObjectId, payload: RecurringIncomeCreate
    ) -> RecurringIncomePublic:
        cat_oid = _parse_oid(payload.category_id, "category_id")
        acct_oid = _parse_oid(payload.account_id, "account_id")

        if await self._repo.find_income_category(user_id=user_id, category_id=cat_oid) is None:
            raise AppException(
                code="INVALID_CATEGORY",
                message="Valid income category is required",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        acct_doc = await self._repo.find_account(user_id=user_id, account_id=acct_oid)
        if acct_doc is None:
            raise AppException(
                code="INVALID_ACCOUNT",
                message="Valid account is required",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        start_utc = _ensure_utc(payload.start_date)
        end_utc = _ensure_utc(payload.end_date) if payload.end_date else None
        if end_utc is not None and end_utc < start_utc:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="end_date must be on or after start_date",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        now = datetime.now(UTC)
        doc = {
            "user_id": user_id,
            "type": "income",
            "title": payload.title.strip(),
            "amount_minor": payload.amount_minor,
            "currency": str(acct_doc.get("currency", "USD")).upper(),
            "category_id": cat_oid,
            "account_id": acct_oid,
            "payment_method": payload.payment_method,
            "frequency": payload.frequency.value,
            "custom_interval_days": payload.custom_interval_days,
            "start_date": start_utc,
            "next_occurrence": start_utc,
            "end_date": end_utc,
            "last_run_at": None,
            "is_active": payload.is_active,
            "is_deleted": False,
            "deleted_at": None,
            "description": payload.description,
            "created_at": now,
            "updated_at": now,
        }
        created = await self._repo.create_recurring_income(doc)
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_recurring_public(created, cat_map, acct_map)

    async def list_recurring(self, *, user_id: ObjectId) -> list[RecurringIncomePublic]:
        docs = await self._repo.list_recurring_income(user_id)
        cat_map, acct_map = await self._lookup_maps(user_id)
        return [self._to_recurring_public(d, cat_map, acct_map) for d in docs]

    async def update_recurring(
        self, *, user_id: ObjectId, recurring_id: str, payload: RecurringIncomeUpdate
    ) -> RecurringIncomePublic:
        oid = _parse_oid(recurring_id, "recurring_id")
        updates: dict[str, Any] = {}
        if payload.title is not None:
            updates["title"] = payload.title.strip()
        if payload.amount_minor is not None:
            updates["amount_minor"] = payload.amount_minor
        if payload.category_id is not None:
            cat_oid = _parse_oid(payload.category_id, "category_id")
            if await self._repo.find_income_category(user_id=user_id, category_id=cat_oid) is None:
                raise AppException(
                    code="INVALID_CATEGORY",
                    message="Valid income category is required",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            updates["category_id"] = cat_oid
        if payload.account_id is not None:
            acct_oid = _parse_oid(payload.account_id, "account_id")
            acct_doc = await self._repo.find_account(user_id=user_id, account_id=acct_oid)
            if acct_doc is None:
                raise AppException(
                    code="INVALID_ACCOUNT",
                    message="Valid account is required",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            updates["account_id"] = acct_oid
            updates["currency"] = str(acct_doc.get("currency", "USD")).upper()
        if payload.payment_method is not None:
            updates["payment_method"] = payload.payment_method
        if payload.frequency is not None:
            updates["frequency"] = payload.frequency.value
        if payload.custom_interval_days is not None:
            updates["custom_interval_days"] = payload.custom_interval_days
        if payload.end_date is not None:
            updates["end_date"] = _ensure_utc(payload.end_date)
        if payload.is_active is not None:
            updates["is_active"] = payload.is_active
        if payload.description is not None:
            updates["description"] = payload.description

        updated = await self._repo.update_recurring_income(
            user_id=user_id, recurring_id=oid, updates=updates
        )
        if updated is None:
            raise AppException(
                code="RECURRING_NOT_FOUND",
                message="Recurring income schedule not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_recurring_public(updated, cat_map, acct_map)

    async def delete_recurring(self, *, user_id: ObjectId, recurring_id: str) -> None:
        oid = _parse_oid(recurring_id, "recurring_id")
        deleted = await self._repo.soft_delete_recurring_income(user_id=user_id, recurring_id=oid)
        if not deleted:
            raise AppException(
                code="RECURRING_NOT_FOUND",
                message="Recurring income schedule not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    async def process_due_recurring_income(self, *, now_utc: datetime | None = None) -> int:
        ref_utc = _ensure_utc(now_utc or datetime.now(UTC))
        due_rules = await self._repo.list_due_recurring_income(ref_utc)
        created_count = 0

        for rule in due_rules:
            user_id: ObjectId = rule["user_id"]
            prefs = await self._repo.get_user_preferences(user_id)
            scheduled_utc = _ensure_utc(rule["next_occurrence"])
            end_utc = _ensure_utc(rule["end_date"]) if rule.get("end_date") else None

            if end_utc is not None and scheduled_utc > end_utc:
                await self._repo.advance_recurring_next_occurrence(
                    recurring_id=rule["_id"],
                    expected_next_utc=scheduled_utc,
                    new_next_utc=None,
                    still_active=False,
                )
                continue

            now = datetime.now(UTC)
            tx_doc: dict[str, Any] = {
                "user_id": user_id,
                "type": "income",
                "status": "posted",
                "is_refund": False,
                "is_deleted": False,
                "deleted_at": None,
                "title": str(rule["title"]),
                "amount_minor": int(rule["amount_minor"]),
                "currency": str(rule.get("currency", "USD")).upper(),
                "category_id": rule["category_id"],
                "account_id": rule["account_id"],
                "payment_method": rule.get("payment_method", "bank_transfer"),
                "occurred_at": scheduled_utc,
                "description": rule.get("description"),
                "notes": "Generated from recurring income schedule",
                "reference_number": None,
                "attachment_name": None,
                "recurring_source_id": rule["_id"],
                "scheduled_for_utc": scheduled_utc,
                "created_at": now,
                "updated_at": now,
            }
            if await self._repo.insert_recurring_occurrence_idempotent(tx_doc):
                created_count += 1

            next_utc = compute_next_occurrence_utc(
                current_utc=scheduled_utc,
                frequency=RecurringFrequency(str(rule["frequency"])),
                timezone_name=prefs["timezone"],
                custom_interval_days=int(rule.get("custom_interval_days", 1)),
            )
            still_active = end_utc is None or next_utc <= end_utc
            await self._repo.advance_recurring_next_occurrence(
                recurring_id=rule["_id"],
                expected_next_utc=scheduled_utc,
                new_next_utc=next_utc,
                still_active=still_active,
            )

        return created_count

