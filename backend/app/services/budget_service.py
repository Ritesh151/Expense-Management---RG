import calendar
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from bson import ObjectId
from fastapi import status

from app.core.currency import get_currency_exponent
from app.core.exceptions import AppException
from app.repositories.budget_repository import BudgetRepository, local_date_range_to_utc
from app.schemas.budgets import (
    AlertType,
    BudgetAccountRef,
    BudgetAlertPublic,
    BudgetAnalyticsResponse,
    BudgetCategoryRef,
    BudgetCategoryUsage,
    BudgetCreate,
    BudgetDashboardTotals,
    BudgetDuplicateRequest,
    BudgetListResponse,
    BudgetPublic,
    BudgetRecommendation,
    BudgetSettingsPublic,
    BudgetSettingsUpdate,
    BudgetStatus,
    BudgetSummaryResponse,
    BudgetTransactionItem,
    BudgetUpdate,
    MonthlyBudgetPoint,
)
from app.utils.date_ranges import validate_timezone


def _parse_object_id(raw: str, label: str = "identifier") -> ObjectId:
    if not ObjectId.is_valid(raw):
        raise AppException(
            code="INVALID_ID",
            message=f"Invalid {label}",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return ObjectId(raw)


def _calc_utilization_pct(spent_minor: int, limit_minor: int) -> float:
    if limit_minor <= 0:
        return 0.0
    pct = (Decimal(spent_minor) * Decimal(100)) / Decimal(limit_minor)
    return float(pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _shift_month_date(d: date, months: int) -> date:
    total = (d.year * 12 + (d.month - 1)) + months
    year, month_zero = divmod(total, 12)
    month = month_zero + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(d.day, last_day))


def _next_period_dates(start_d: date, end_d: date, frequency: str) -> tuple[date, date]:
    if frequency == "weekly":
        return start_d + timedelta(days=7), end_d + timedelta(days=7)
    if frequency == "monthly":
        next_start = _shift_month_date(start_d, 1)
        if start_d.day == 1 and end_d.day == calendar.monthrange(end_d.year, end_d.month)[1]:
            next_end = date(
                next_start.year,
                next_start.month,
                calendar.monthrange(next_start.year, next_start.month)[1],
            )
        else:
            span = (end_d - start_d).days
            next_end = next_start + timedelta(days=span)
        return next_start, next_end
    if frequency == "yearly":
        next_start = _shift_month_date(start_d, 12)
        next_end = _shift_month_date(end_d, 12)
        return next_start, next_end
    span = (end_d - start_d).days + 1
    return start_d + timedelta(days=span), end_d + timedelta(days=span)


class BudgetService:
    """Authoritative backend budget tracking, alert, analytics, and settings service."""

    def __init__(self, repo: BudgetRepository) -> None:
        self._repo = repo

    def _compute_effective_status(
        self,
        *,
        stored_status: str,
        start_d: date,
        end_d: date,
        tz_name: str,
        now_utc: datetime,
    ) -> BudgetStatus:
        if stored_status == "archived":
            return "archived"
        today_local = now_utc.astimezone(ZoneInfo(tz_name)).date()
        if today_local < start_d:
            return "upcoming"
        if today_local > end_d:
            return "completed"
        return "active"

    async def _validate_categories_and_accounts(
        self,
        *,
        user_id: ObjectId,
        category_ids: list[str],
        account_ids: list[str],
        reject_archived_categories: bool,
    ) -> tuple[list[ObjectId], list[ObjectId]]:
        cat_oids = [_parse_object_id(cid, "category_id") for cid in category_ids]
        acct_oids = [_parse_object_id(aid, "account_id") for aid in account_ids]

        if cat_oids:
            cats = await self._repo.find_categories_for_user(user_id=user_id, category_ids=cat_oids)
            found_map = {c["_id"]: c for c in cats}
            for oid in cat_oids:
                cat_doc = found_map.get(oid)
                if cat_doc is None:
                    raise AppException(
                        code="CATEGORY_NOT_FOUND",
                        message="One or more selected categories do not exist",
                        status_code=status.HTTP_404_NOT_FOUND,
                    )
                if reject_archived_categories and not bool(cat_doc.get("is_active", True)):
                    raise AppException(
                        code="ARCHIVED_CATEGORY_NOT_ALLOWED",
                        message=f"Archived category '{cat_doc.get('name', '')}' cannot be used",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )

        if acct_oids:
            accts = await self._repo.find_accounts_for_user(user_id=user_id, account_ids=acct_oids)
            if len(accts) != len(acct_oids):
                raise AppException(
                    code="ACCOUNT_NOT_FOUND",
                    message="One or more selected accounts do not exist",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

        return cat_oids, acct_oids

    async def _evaluate_and_store_alerts(
        self,
        *,
        user_id: ObjectId,
        doc: dict[str, Any],
        effective_status: BudgetStatus,
        spent_minor: int,
        effective_limit_minor: int,
        utilization_pct: float,
        user_notifications_enabled: bool,
        now_utc: datetime,
    ) -> None:
        if effective_status == "archived" or effective_status == "upcoming":
            return

        budget_id = doc["_id"]
        budget_name = str(doc["name"])
        currency = str(doc["currency"])
        period_key = f"{doc['start_date']}:{doc['end_date']}"
        delivery_status = (
            "delivered"
            if (bool(doc.get("notifications_enabled", True)) and user_notifications_enabled)
            else "skipped_disabled"
        )

        thresholds = sorted({int(t) for t in doc.get("alert_thresholds", [50, 75, 90, 100])})
        for threshold in thresholds:
            if utilization_pct >= threshold:
                if threshold >= 100:
                    alert_type: AlertType = "exceeded"
                    msg = (
                        f"Budget '{budget_name}' has reached {utilization_pct:.1f}% "
                        f"(exceeded {threshold}% threshold)."
                    )
                elif threshold >= 90:
                    alert_type = "nearly_exhausted"
                    msg = f"Budget '{budget_name}' is nearly exhausted at {utilization_pct:.1f}%."
                else:
                    alert_type = "approaching_limit"
                    msg = f"Budget '{budget_name}' reached {utilization_pct:.1f}% of its limit."

                await self._repo.create_alert_if_new(
                    {
                        "user_id": user_id,
                        "budget_id": budget_id,
                        "budget_name": budget_name,
                        "period_key": period_key,
                        "threshold_pct": threshold,
                        "alert_type": alert_type,
                        "utilization_pct": utilization_pct,
                        "spent_minor": spent_minor,
                        "limit_minor": effective_limit_minor,
                        "currency": currency,
                        "delivery_status": delivery_status,
                        "is_read": False,
                        "message": msg,
                        "created_at": now_utc,
                    }
                )

        if effective_status == "completed":
            await self._repo.create_alert_if_new(
                {
                    "user_id": user_id,
                    "budget_id": budget_id,
                    "budget_name": budget_name,
                    "period_key": period_key,
                    "threshold_pct": 0,
                    "alert_type": "period_completed",
                    "utilization_pct": utilization_pct,
                    "spent_minor": spent_minor,
                    "limit_minor": effective_limit_minor,
                    "currency": currency,
                    "delivery_status": delivery_status,
                    "is_read": False,
                    "message": (
                        f"Budget period for '{budget_name}' completed at "
                        f"{utilization_pct:.1f}% utilization."
                    ),
                    "created_at": now_utc,
                }
            )

    async def _build_budget_public(
        self,
        *,
        user_id: ObjectId,
        doc: dict[str, Any],
        user_notifications_enabled: bool,
        now_utc: datetime,
        evaluate_alerts: bool = True,
    ) -> tuple[BudgetPublic, dict[ObjectId | None, int]]:
        start_d = date.fromisoformat(str(doc["start_date"]))
        end_d = date.fromisoformat(str(doc["end_date"]))
        tz_name = str(doc.get("timezone", "UTC"))
        currency = str(doc["currency"]).upper()
        cat_oids: list[ObjectId] = list(doc.get("category_ids", []))
        acct_oids: list[ObjectId] = list(doc.get("account_ids", []))

        start_utc, end_utc = local_date_range_to_utc(start_d, end_d, tz_name)
        spent_minor, by_cat = await self._repo.aggregate_budget_spending(
            user_id=user_id,
            currency=currency,
            start_utc=start_utc,
            end_utc=end_utc,
            category_ids=cat_oids,
            account_ids=acct_oids,
        )

        amount_minor = int(doc["amount_minor"])
        rollover_minor = int(doc.get("rollover_amount_minor", 0))
        effective_limit_minor = max(0, amount_minor + rollover_minor)
        remaining_minor = effective_limit_minor - spent_minor
        utilization_pct = _calc_utilization_pct(spent_minor, effective_limit_minor)
        stored_status = str(doc.get("status", "active"))
        effective_status = self._compute_effective_status(
            stored_status=stored_status,
            start_d=start_d,
            end_d=end_d,
            tz_name=tz_name,
            now_utc=now_utc,
        )

        if evaluate_alerts:
            await self._evaluate_and_store_alerts(
                user_id=user_id,
                doc=doc,
                effective_status=effective_status,
                spent_minor=spent_minor,
                effective_limit_minor=effective_limit_minor,
                utilization_pct=utilization_pct,
                user_notifications_enabled=user_notifications_enabled,
                now_utc=now_utc,
            )

        cat_map = await self._repo.lookup_categories_map(user_id=user_id, category_ids=cat_oids)
        acct_map = await self._repo.lookup_accounts_map(user_id=user_id, account_ids=acct_oids)

        categories = [
            BudgetCategoryRef(
                id=str(cid),
                name=str(cat_map[cid].get("name", "Category")) if cid in cat_map else "Category",
                color=str(cat_map[cid].get("color", "#577A62")) if cid in cat_map else "#577A62",
                icon=str(cat_map[cid].get("icon", "tag")) if cid in cat_map else "tag",
                is_active=bool(cat_map[cid].get("is_active", True)) if cid in cat_map else False,
            )
            for cid in cat_oids
        ]
        accounts = [
            BudgetAccountRef(
                id=str(aid),
                name=str(acct_map[aid].get("name", "Account")) if aid in acct_map else "Account",
                currency=str(acct_map[aid].get("currency", currency))
                if aid in acct_map
                else currency,
            )
            for aid in acct_oids
        ]

        public = BudgetPublic(
            id=str(doc["_id"]),
            name=str(doc["name"]),
            budget_type=doc["budget_type"],
            frequency=doc.get("frequency", "monthly"),
            status="archived" if stored_status == "archived" else "active",
            effective_status=effective_status,
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            amount_minor=amount_minor,
            rollover_amount_minor=rollover_minor,
            effective_limit_minor=effective_limit_minor,
            spent_minor=spent_minor,
            remaining_minor=remaining_minor,
            utilization_pct=utilization_pct,
            is_overspent=spent_minor > effective_limit_minor,
            start_date=start_d,
            end_date=end_d,
            timezone=tz_name,
            category_ids=[str(cid) for cid in cat_oids],
            categories=categories,
            account_ids=[str(aid) for aid in acct_oids],
            accounts=accounts,
            alert_thresholds=[int(t) for t in doc.get("alert_thresholds", [50, 75, 90, 100])],
            notifications_enabled=bool(doc.get("notifications_enabled", True)),
            rollover_policy=doc.get("rollover_policy", "none"),
            notes=doc.get("notes"),
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )
        return public, by_cat

    async def create_budget(
        self,
        *,
        user_id: ObjectId,
        payload: BudgetCreate,
    ) -> BudgetPublic:
        settings = await self._repo.get_user_settings(user_id)
        tz_name = payload.timezone or settings["timezone"]
        validate_timezone(tz_name)

        cat_oids, acct_oids = await self._validate_categories_and_accounts(
            user_id=user_id,
            category_ids=payload.category_ids,
            account_ids=payload.account_ids,
            reject_archived_categories=True,
        )

        start_str = payload.start_date.isoformat()
        end_str = payload.end_date.isoformat()

        if payload.status == "active":
            overlap = await self._repo.find_overlapping_budget(
                user_id=user_id,
                budget_type=payload.budget_type,
                currency=payload.currency,
                start_date_str=start_str,
                end_date_str=end_str,
                category_ids=cat_oids,
            )
            if overlap is not None:
                raise AppException(
                    code="BUDGET_OVERLAP",
                    message=f"Overlaps with existing active budget '{overlap.get('name', '')}'",
                    status_code=status.HTTP_409_CONFLICT,
                )

        now_utc = datetime.now(UTC)
        doc: dict[str, Any] = {
            "user_id": user_id,
            "name": payload.name,
            "budget_type": payload.budget_type,
            "frequency": payload.frequency,
            "status": payload.status,
            "currency": payload.currency,
            "amount_minor": payload.amount_minor,
            "limit_minor": payload.amount_minor,
            "rollover_amount_minor": 0,
            "start_date": start_str,
            "end_date": end_str,
            "month": payload.start_date.strftime("%Y-%m"),
            "timezone": tz_name,
            "category_ids": cat_oids,
            "category_id": cat_oids[0] if len(cat_oids) == 1 else None,
            "account_ids": acct_oids,
            "alert_thresholds": payload.alert_thresholds,
            "notifications_enabled": payload.notifications_enabled,
            "rollover_policy": payload.rollover_policy,
            "notes": payload.notes,
            "is_deleted": False,
            "created_at": now_utc,
            "updated_at": now_utc,
        }
        inserted = await self._repo.insert_budget(doc)
        public, _ = await self._build_budget_public(
            user_id=user_id,
            doc=inserted,
            user_notifications_enabled=settings["budget_notifications_enabled"],
            now_utc=now_utc,
        )
        return public

    async def list_budgets(
        self,
        *,
        user_id: ObjectId,
        status_filter: str | None = None,
        budget_type: str | None = None,
        currency: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> BudgetListResponse:
        settings = await self._repo.get_user_settings(user_id)
        now_utc = datetime.now(UTC)
        docs = await self._repo.list_budgets(
            user_id=user_id,
            status_filter=status_filter,
            budget_type=budget_type,
            currency=currency,
            search=search,
        )

        items: list[BudgetPublic] = []
        for doc in docs:
            pub, _ = await self._build_budget_public(
                user_id=user_id,
                doc=doc,
                user_notifications_enabled=settings["budget_notifications_enabled"],
                now_utc=now_utc,
            )
            if (
                status_filter in {"active", "upcoming", "completed"}
                and pub.effective_status != status_filter
            ):
                continue
            items.append(pub)

        target_currency = (currency or settings["default_budget_currency"]).upper()
        matching_currency_items = [
            i for i in items if i.currency == target_currency and i.effective_status != "archived"
        ]
        total_budget = sum(i.effective_limit_minor for i in matching_currency_items)
        total_spent = sum(i.spent_minor for i in matching_currency_items)
        summary = BudgetDashboardTotals(
            currency=target_currency,
            minor_unit_exponent=get_currency_exponent(target_currency),
            total_budget_minor=total_budget,
            total_spent_minor=total_spent,
            total_remaining_minor=total_budget - total_spent,
            overall_utilization_pct=_calc_utilization_pct(total_spent, total_budget),
            active_count=sum(1 for i in items if i.effective_status == "active"),
            completed_count=sum(1 for i in items if i.effective_status == "completed"),
            overspent_count=sum(
                1 for i in items if i.is_overspent and i.effective_status != "archived"
            ),
            upcoming_count=sum(1 for i in items if i.effective_status == "upcoming"),
        )

        total_items = len(items)
        total_pages = max(1, (total_items + page_size - 1) // page_size)
        start_idx = (page - 1) * page_size
        paged_items = items[start_idx : start_idx + page_size]

        return BudgetListResponse(
            items=paged_items,
            summary=summary,
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
        )

    async def get_budget(
        self,
        *,
        user_id: ObjectId,
        budget_id: str,
    ) -> BudgetPublic:
        oid = _parse_object_id(budget_id, "budget_id")
        doc = await self._repo.find_budget_by_id(user_id=user_id, budget_id=oid)
        if doc is None:
            raise AppException(
                code="BUDGET_NOT_FOUND",
                message="Budget not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        settings = await self._repo.get_user_settings(user_id)
        pub, _ = await self._build_budget_public(
            user_id=user_id,
            doc=doc,
            user_notifications_enabled=settings["budget_notifications_enabled"],
            now_utc=datetime.now(UTC),
        )
        return pub

    async def update_budget(
        self,
        *,
        user_id: ObjectId,
        budget_id: str,
        payload: BudgetUpdate,
    ) -> BudgetPublic:
        oid = _parse_object_id(budget_id, "budget_id")
        existing = await self._repo.find_budget_by_id(user_id=user_id, budget_id=oid)
        if existing is None:
            raise AppException(
                code="BUDGET_NOT_FOUND",
                message="Budget not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        updates: dict[str, Any] = {}
        data = payload.model_dump(exclude_unset=True)

        new_start = data.get("start_date") or date.fromisoformat(str(existing["start_date"]))
        new_end = data.get("end_date") or date.fromisoformat(str(existing["end_date"]))
        if new_end < new_start:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="end_date must not precede start_date",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if "timezone" in data and data["timezone"] is not None:
            validate_timezone(data["timezone"])
            updates["timezone"] = data["timezone"]

        cat_oids = list(existing.get("category_ids", []))
        acct_oids = list(existing.get("account_ids", []))
        if "category_ids" in data and data["category_ids"] is not None:
            cat_oids, _ = await self._validate_categories_and_accounts(
                user_id=user_id,
                category_ids=data["category_ids"],
                account_ids=[],
                reject_archived_categories=True,
            )
            updates["category_ids"] = cat_oids
            updates["category_id"] = cat_oids[0] if len(cat_oids) == 1 else None

        if "account_ids" in data and data["account_ids"] is not None:
            _, acct_oids = await self._validate_categories_and_accounts(
                user_id=user_id,
                category_ids=[],
                account_ids=data["account_ids"],
                reject_archived_categories=False,
            )
            updates["account_ids"] = acct_oids

        new_type = str(data.get("budget_type", existing["budget_type"]))
        if new_type == "category" and not cat_oids:
            raise AppException(
                code="CATEGORY_REQUIRED",
                message="At least one category is required for a category budget",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        new_status = str(data.get("status", existing["status"]))
        if new_status == "active":
            overlap = await self._repo.find_overlapping_budget(
                user_id=user_id,
                budget_type=new_type,
                currency=str(existing["currency"]),
                start_date_str=new_start.isoformat(),
                end_date_str=new_end.isoformat(),
                category_ids=cat_oids,
                exclude_budget_id=oid,
            )
            if overlap is not None:
                raise AppException(
                    code="BUDGET_OVERLAP",
                    message=f"Overlaps with existing active budget '{overlap.get('name', '')}'",
                    status_code=status.HTTP_409_CONFLICT,
                )

        for field in (
            "name",
            "budget_type",
            "frequency",
            "alert_thresholds",
            "notifications_enabled",
            "rollover_policy",
            "notes",
            "status",
        ):
            if field in data:
                updates[field] = data[field]

        if "amount_minor" in data and data["amount_minor"] is not None:
            updates["amount_minor"] = data["amount_minor"]
            updates["limit_minor"] = data["amount_minor"]

        if "start_date" in data:
            updates["start_date"] = new_start.isoformat()
            updates["month"] = new_start.strftime("%Y-%m")
        if "end_date" in data:
            updates["end_date"] = new_end.isoformat()

        updates["updated_at"] = datetime.now(UTC)
        updated = await self._repo.update_budget_fields(
            user_id=user_id, budget_id=oid, updates=updates
        )
        if updated is None:
            raise AppException(
                code="BUDGET_NOT_FOUND",
                message="Budget not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        settings = await self._repo.get_user_settings(user_id)
        pub, _ = await self._build_budget_public(
            user_id=user_id,
            doc=updated,
            user_notifications_enabled=settings["budget_notifications_enabled"],
            now_utc=datetime.now(UTC),
        )
        return pub

    async def delete_or_archive_budget(
        self,
        *,
        user_id: ObjectId,
        budget_id: str,
    ) -> str:
        oid = _parse_object_id(budget_id, "budget_id")
        doc = await self._repo.find_budget_by_id(user_id=user_id, budget_id=oid)
        if doc is None:
            raise AppException(
                code="BUDGET_NOT_FOUND",
                message="Budget not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        now_utc = datetime.now(UTC)
        start_d = date.fromisoformat(str(doc["start_date"]))
        end_d = date.fromisoformat(str(doc["end_date"]))
        tz_name = str(doc.get("timezone", "UTC"))
        start_utc, end_utc = local_date_range_to_utc(start_d, end_d, tz_name)
        spent_minor, _ = await self._repo.aggregate_budget_spending(
            user_id=user_id,
            currency=str(doc["currency"]),
            start_utc=start_utc,
            end_utc=end_utc,
            category_ids=list(doc.get("category_ids", [])),
            account_ids=list(doc.get("account_ids", [])),
        )
        alerts = await self._repo.list_alerts(user_id=user_id, budget_id=oid, limit=1)

        if spent_minor > 0 or alerts:
            await self._repo.update_budget_fields(
                user_id=user_id,
                budget_id=oid,
                updates={"status": "archived", "updated_at": now_utc},
            )
            return "Budget archived to preserve spending history"

        await self._repo.soft_delete_budget(user_id=user_id, budget_id=oid, now_utc=now_utc)
        return "Budget deleted"

    async def duplicate_budget(
        self,
        *,
        user_id: ObjectId,
        budget_id: str,
        payload: BudgetDuplicateRequest,
    ) -> BudgetPublic:
        oid = _parse_object_id(budget_id, "budget_id")
        doc = await self._repo.find_budget_by_id(user_id=user_id, budget_id=oid)
        if doc is None:
            raise AppException(
                code="BUDGET_NOT_FOUND",
                message="Budget not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        settings = await self._repo.get_user_settings(user_id)
        now_utc = datetime.now(UTC)
        source_pub, _ = await self._build_budget_public(
            user_id=user_id,
            doc=doc,
            user_notifications_enabled=settings["budget_notifications_enabled"],
            now_utc=now_utc,
            evaluate_alerts=False,
        )

        if payload.start_date and payload.end_date:
            next_start, next_end = payload.start_date, payload.end_date
        else:
            next_start, next_end = _next_period_dates(
                source_pub.start_date,
                source_pub.end_date,
                source_pub.frequency,
            )
        if next_end < next_start:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="end_date must not precede start_date",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        rollover_minor = 0
        if payload.apply_rollover and source_pub.rollover_policy != "none":
            if source_pub.rollover_policy == "carry_unused":
                rollover_minor = max(0, source_pub.remaining_minor)
            elif source_pub.rollover_policy == "carry_all":
                rollover_minor = source_pub.remaining_minor

        cat_oids = list(doc.get("category_ids", []))
        overlap = await self._repo.find_overlapping_budget(
            user_id=user_id,
            budget_type=source_pub.budget_type,
            currency=source_pub.currency,
            start_date_str=next_start.isoformat(),
            end_date_str=next_end.isoformat(),
            category_ids=cat_oids,
        )
        if overlap is not None:
            raise AppException(
                code="BUDGET_OVERLAP",
                message=f"Overlaps with existing active budget '{overlap.get('name', '')}'",
                status_code=status.HTTP_409_CONFLICT,
            )

        new_doc: dict[str, Any] = {
            "user_id": user_id,
            "name": payload.name or f"{source_pub.name} ({next_start.strftime('%b %Y')})",
            "budget_type": source_pub.budget_type,
            "frequency": source_pub.frequency,
            "status": "active",
            "currency": source_pub.currency,
            "amount_minor": source_pub.amount_minor,
            "limit_minor": source_pub.amount_minor,
            "rollover_amount_minor": rollover_minor,
            "start_date": next_start.isoformat(),
            "end_date": next_end.isoformat(),
            "month": next_start.strftime("%Y-%m"),
            "timezone": source_pub.timezone,
            "category_ids": cat_oids,
            "category_id": cat_oids[0] if len(cat_oids) == 1 else None,
            "account_ids": list(doc.get("account_ids", [])),
            "alert_thresholds": source_pub.alert_thresholds,
            "notifications_enabled": source_pub.notifications_enabled,
            "rollover_policy": source_pub.rollover_policy,
            "notes": source_pub.notes,
            "is_deleted": False,
            "created_at": now_utc,
            "updated_at": now_utc,
        }
        inserted = await self._repo.insert_budget(new_doc)
        created_pub, _ = await self._build_budget_public(
            user_id=user_id,
            doc=inserted,
            user_notifications_enabled=settings["budget_notifications_enabled"],
            now_utc=now_utc,
        )
        return created_pub

    async def get_budget_summary(
        self,
        *,
        user_id: ObjectId,
        budget_id: str,
    ) -> BudgetSummaryResponse:
        oid = _parse_object_id(budget_id, "budget_id")
        doc = await self._repo.find_budget_by_id(user_id=user_id, budget_id=oid)
        if doc is None:
            raise AppException(
                code="BUDGET_NOT_FOUND",
                message="Budget not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        settings = await self._repo.get_user_settings(user_id)
        now_utc = datetime.now(UTC)
        pub, by_cat = await self._build_budget_public(
            user_id=user_id,
            doc=doc,
            user_notifications_enabled=settings["budget_notifications_enabled"],
            now_utc=now_utc,
        )

        start_utc, end_utc = local_date_range_to_utc(pub.start_date, pub.end_date, pub.timezone)
        cat_oids = list(doc.get("category_ids", []))
        acct_oids = list(doc.get("account_ids", []))
        tx_docs = await self._repo.list_eligible_transactions(
            user_id=user_id,
            currency=pub.currency,
            start_utc=start_utc,
            end_utc=end_utc,
            category_ids=cat_oids,
            account_ids=acct_oids,
            limit=100,
        )

        tx_cat_ids = list(
            ({t["category_id"] for t in tx_docs if t.get("category_id")} | set(by_cat.keys()))
            - {None}
        )
        tx_acct_ids = list({t["account_id"] for t in tx_docs if t.get("account_id")})
        cat_map = await self._repo.lookup_categories_map(
            user_id=user_id, category_ids=[c for c in tx_cat_ids if c is not None]
        )
        acct_map = await self._repo.lookup_accounts_map(user_id=user_id, account_ids=tx_acct_ids)

        eligible_transactions = [
            BudgetTransactionItem(
                id=str(t["_id"]),
                title=str(t.get("title", "Expense")),
                amount_minor=int(t["amount_minor"]),
                is_refund=bool(t.get("is_refund", False)),
                currency=str(t.get("currency", pub.currency)),
                minor_unit_exponent=pub.minor_unit_exponent,
                category_id=str(t["category_id"]) if t.get("category_id") else None,
                category_name=str(cat_map[t["category_id"]].get("name", "Uncategorized"))
                if t.get("category_id") in cat_map
                else "Uncategorized",
                account_id=str(t["account_id"]) if t.get("account_id") else None,
                account_name=str(acct_map[t["account_id"]].get("name", "Account"))
                if t.get("account_id") in acct_map
                else "Account",
                occurred_at=t["occurred_at"],
            )
            for t in tx_docs
        ]

        breakdown: list[BudgetCategoryUsage] = []
        for cid_opt, spent in by_cat.items():
            c_doc = cat_map.get(cid_opt) if cid_opt is not None else None
            c_name = str(c_doc.get("name", "Uncategorized")) if c_doc else "Uncategorized"
            c_color = str(c_doc.get("color", "#577A62")) if c_doc else "#577A62"
            breakdown.append(
                BudgetCategoryUsage(
                    category_id=str(cid_opt) if cid_opt is not None else None,
                    category_name=c_name,
                    color=c_color,
                    budgeted_minor=pub.effective_limit_minor,
                    spent_minor=spent,
                    remaining_minor=pub.effective_limit_minor - spent,
                    utilization_pct=_calc_utilization_pct(spent, pub.effective_limit_minor),
                    is_overspent=spent > pub.effective_limit_minor,
                )
            )
        breakdown.sort(key=lambda item: item.spent_minor, reverse=True)

        alert_docs = await self._repo.list_alerts(user_id=user_id, budget_id=oid, limit=50)
        alerts = [self._to_alert_public(a) for a in alert_docs]

        return BudgetSummaryResponse(
            budget=pub,
            eligible_transactions=eligible_transactions,
            category_breakdown=breakdown,
            alerts=alerts,
        )

    async def list_category_budgets(
        self,
        *,
        user_id: ObjectId,
        currency: str | None = None,
    ) -> list[BudgetCategoryUsage]:
        list_resp = await self.list_budgets(
            user_id=user_id,
            currency=currency,
            page=1,
            page_size=200,
        )
        cat_totals: dict[str, dict[str, Any]] = {}
        for item in list_resp.items:
            if item.effective_status == "archived":
                continue
            if len(item.categories) == 1:
                cat = item.categories[0]
                entry = cat_totals.setdefault(
                    cat.id,
                    {
                        "category_id": cat.id,
                        "category_name": cat.name,
                        "color": cat.color,
                        "budgeted_minor": 0,
                        "spent_minor": 0,
                    },
                )
                entry["budgeted_minor"] += item.effective_limit_minor
                entry["spent_minor"] += item.spent_minor

        usages = [
            BudgetCategoryUsage(
                category_id=v["category_id"],
                category_name=v["category_name"],
                color=v["color"],
                budgeted_minor=v["budgeted_minor"],
                spent_minor=v["spent_minor"],
                remaining_minor=v["budgeted_minor"] - v["spent_minor"],
                utilization_pct=_calc_utilization_pct(v["spent_minor"], v["budgeted_minor"]),
                is_overspent=v["spent_minor"] > v["budgeted_minor"],
            )
            for v in cat_totals.values()
        ]
        usages.sort(key=lambda u: u.utilization_pct, reverse=True)
        return usages

    async def get_analytics(
        self,
        *,
        user_id: ObjectId,
        currency: str | None = None,
    ) -> BudgetAnalyticsResponse:
        settings = await self._repo.get_user_settings(user_id)
        target_currency = (currency or settings["default_budget_currency"]).upper()
        list_resp = await self.list_budgets(
            user_id=user_id,
            currency=target_currency,
            page=1,
            page_size=500,
        )
        items = [i for i in list_resp.items if i.effective_status != "archived"]

        month_agg: dict[str, dict[str, int]] = defaultdict(lambda: {"budgeted": 0, "spent": 0})
        for item in items:
            m_key = item.start_date.strftime("%Y-%m")
            month_agg[m_key]["budgeted"] += item.effective_limit_minor
            month_agg[m_key]["spent"] += item.spent_minor

        monthly_performance = [
            MonthlyBudgetPoint(
                month=m,
                budgeted_minor=vals["budgeted"],
                spent_minor=vals["spent"],
                utilization_pct=_calc_utilization_pct(vals["spent"], vals["budgeted"]),
            )
            for m, vals in sorted(month_agg.items())
        ]

        category_spending = await self.list_category_budgets(
            user_id=user_id, currency=target_currency
        )

        recommendations: list[BudgetRecommendation] = []
        if not items:
            recommendations.append(
                BudgetRecommendation(
                    kind="insufficient_data",
                    title="Insufficient budget history",
                    detail=(
                        "Create at least one active or completed budget to unlock "
                        "data-driven spending observations."
                    ),
                )
            )
        else:
            for cat in category_spending:
                if cat.is_overspent:
                    recommendations.append(
                        BudgetRecommendation(
                            kind="overspending",
                            title=f"{cat.category_name} exceeded its budget",
                            detail=(
                                f"Utilization reached {cat.utilization_pct:.1f}%. "
                                "Review recent expenses or adjust next period's limit."
                            ),
                            category_name=cat.category_name,
                        )
                    )
                elif cat.utilization_pct > 0 and cat.utilization_pct <= 60.0:
                    recommendations.append(
                        BudgetRecommendation(
                            kind="under_budget",
                            title=f"{cat.category_name} is well under budget",
                            detail=(
                                f"Only {cat.utilization_pct:.1f}% of the allocated limit was used."
                            ),
                            category_name=cat.category_name,
                        )
                    )
            if len(monthly_performance) >= 2:
                prev_m, curr_m = monthly_performance[-2], monthly_performance[-1]
                if curr_m.spent_minor > prev_m.spent_minor and prev_m.spent_minor > 0:
                    delta_pct = _calc_utilization_pct(
                        curr_m.spent_minor - prev_m.spent_minor, prev_m.spent_minor
                    )
                    recommendations.append(
                        BudgetRecommendation(
                            kind="spending_increase",
                            title=f"Spending rose {delta_pct:.1f}% vs {prev_m.month}",
                            detail=(
                                f"Total tracked budget spending increased in "
                                f"{curr_m.month} compared with {prev_m.month}."
                            ),
                        )
                    )
            if not recommendations:
                recommendations.append(
                    BudgetRecommendation(
                        kind="insufficient_data",
                        title="Tracking on pace",
                        detail=(
                            "Current budgets are within expected limits. More "
                            "historical periods will surface multi-month trends."
                        ),
                    )
                )

        total_budgeted = sum(i.effective_limit_minor for i in items)
        total_spent = sum(i.spent_minor for i in items)
        return BudgetAnalyticsResponse(
            currency=target_currency,
            minor_unit_exponent=get_currency_exponent(target_currency),
            monthly_performance=monthly_performance,
            category_spending=category_spending,
            overspending_count=sum(1 for i in items if i.is_overspent),
            total_budgeted_minor=total_budgeted,
            total_spent_minor=total_spent,
            overall_utilization_pct=_calc_utilization_pct(total_spent, total_budgeted),
            recommendations=recommendations,
        )

    def _to_alert_public(self, doc: dict[str, Any]) -> BudgetAlertPublic:
        currency = str(doc.get("currency", "USD")).upper()
        return BudgetAlertPublic(
            id=str(doc["_id"]),
            budget_id=str(doc["budget_id"]),
            budget_name=str(doc["budget_name"]),
            period_key=str(doc["period_key"]),
            threshold_pct=int(doc["threshold_pct"]),
            alert_type=doc["alert_type"],
            utilization_pct=float(doc["utilization_pct"]),
            spent_minor=int(doc["spent_minor"]),
            limit_minor=int(doc["limit_minor"]),
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            delivery_status=doc.get("delivery_status", "delivered"),
            is_read=bool(doc.get("is_read", False)),
            message=str(doc["message"]),
            created_at=doc["created_at"],
        )

    async def list_alerts(
        self,
        *,
        user_id: ObjectId,
        unread_only: bool = False,
    ) -> list[BudgetAlertPublic]:
        docs = await self._repo.list_alerts(user_id=user_id, unread_only=unread_only)
        return [self._to_alert_public(doc) for doc in docs]

    async def mark_alert_read(self, *, user_id: ObjectId, alert_id: str) -> None:
        oid = _parse_object_id(alert_id, "alert_id")
        updated = await self._repo.mark_alert_read(user_id=user_id, alert_id=oid)
        if not updated:
            raise AppException(
                code="ALERT_NOT_FOUND",
                message="Alert not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    async def get_settings(self, *, user_id: ObjectId) -> BudgetSettingsPublic:
        raw = await self._repo.get_user_settings(user_id)
        return BudgetSettingsPublic(
            default_budget_currency=raw["default_budget_currency"],
            default_alert_thresholds=raw["default_alert_thresholds"],
            budget_notifications_enabled=raw["budget_notifications_enabled"],
            default_rollover_policy=raw["default_rollover_policy"],
            week_starts_on=raw["week_starts_on"],
            timezone=raw["timezone"],
        )

    async def update_settings(
        self,
        *,
        user_id: ObjectId,
        payload: BudgetSettingsUpdate,
    ) -> BudgetSettingsPublic:
        updates = payload.model_dump(exclude_unset=True)
        if "timezone" in updates and updates["timezone"] is not None:
            validate_timezone(updates["timezone"])
        if updates:
            await self._repo.upsert_user_settings(
                user_id=user_id,
                updates=updates,
                now_utc=datetime.now(UTC),
            )
        return await self.get_settings(user_id=user_id)
