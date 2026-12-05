from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from math import ceil
from typing import Any
from zoneinfo import ZoneInfo

from bson import ObjectId
from fastapi import status

from app.core.currency import get_currency_exponent
from app.core.exceptions import AppException
from app.repositories.expense_repository import ExpenseRepository
from app.schemas.expense import (
    ExpenseAnalyticsResponse,
    ExpenseAttachmentPublic,
    ExpenseBreakdownItem,
    ExpenseCategoryCreate,
    ExpenseCategoryPublic,
    ExpenseCategoryUpdate,
    ExpenseCreate,
    ExpenseListResponse,
    ExpensePublic,
    ExpenseSeriesPoint,
    ExpenseSummaryResponse,
    ExpenseUpdate,
    RecurringExpenseCreate,
    RecurringExpensePublic,
    RecurringExpenseUpdate,
    RecurringOccurrencePublic,
)
from app.schemas.income import IncomeAccountOption
from app.services.storage_service import PrivateStorageService
from app.utils.recurrence import RecurringFrequency, compute_next_occurrence_utc

_BREAKDOWN_COLORS = [
    "#B96B65",
    "#C69A50",
    "#718BA8",
    "#577A62",
    "#8E9B90",
    "#A3A49D",
]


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


class ExpenseService:
    """Business logic for expenses, receipts, categories, analytics, and recurring schedules."""

    def __init__(self, repo: ExpenseRepository, storage: PrivateStorageService) -> None:
        self._repo = repo
        self._storage = storage

    async def _lookup_maps(
        self, user_id: ObjectId
    ) -> tuple[dict[ObjectId, dict[str, Any]], dict[ObjectId, dict[str, Any]]]:
        cats = await self._repo.list_expense_categories(user_id)
        accts = await self._repo.list_active_accounts(user_id)
        return ({c["_id"]: c for c in cats}, {a["_id"]: a for a in accts})

    def _to_expense_public(
        self,
        doc: dict[str, Any],
        cat_map: dict[ObjectId, dict[str, Any]],
        acct_map: dict[ObjectId, dict[str, Any]],
    ) -> ExpensePublic:
        cat_oid = doc.get("category_id")
        acct_oid = doc["account_id"]
        cat_doc = cat_map.get(cat_oid) if cat_oid else None
        acct_doc = acct_map.get(acct_oid)
        currency = str(doc.get("currency", "USD")).upper()

        attachments = [
            ExpenseAttachmentPublic(
                attachment_id=str(att["attachment_id"]),
                original_filename=str(att["original_filename"]),
                mime_type=str(att["mime_type"]),
                size_bytes=int(att["size_bytes"]),
                uploaded_at=att["uploaded_at"],
            )
            for att in (doc.get("attachments") or [])
        ]

        return ExpensePublic(
            id=str(doc["_id"]),
            title=str(doc["title"]),
            amount_minor=int(doc["amount_minor"]),
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            category_id=str(cat_oid) if cat_oid else None,
            category_name=str(cat_doc["name"]) if cat_doc else "Uncategorized",
            category_color=str(cat_doc.get("color", "#B96B65")) if cat_doc else "#B96B65",
            account_id=str(acct_oid),
            account_name=str(acct_doc["name"]) if acct_doc else "Account",
            account_type=str(acct_doc.get("account_type", "checking")) if acct_doc else "checking",
            payment_method=doc.get("payment_method", "debit_card"),
            occurred_at=doc["occurred_at"],
            merchant=doc.get("merchant"),
            description=doc.get("description"),
            notes=doc.get("notes"),
            reference_number=doc.get("reference_number"),
            tags=list(doc.get("tags") or []),
            attachments=attachments,
            status=doc.get("status", "posted"),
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

    async def list_categories(self, user_id: ObjectId) -> list[ExpenseCategoryPublic]:
        await self._repo.ensure_default_expense_categories(user_id)
        docs = await self._repo.list_expense_categories(user_id)
        return [
            ExpenseCategoryPublic(
                id=str(d["_id"]),
                name=str(d["name"]),
                description=d.get("description"),
                icon=str(d.get("icon", "receipt")),
                color=str(d.get("color", "#B96B65")),
                category_type="expense",
                is_active=bool(d.get("is_active", True)),
                is_system=bool(d.get("is_system", False)),
                created_at=d["created_at"],
            )
            for d in docs
        ]

    async def create_category(
        self, *, user_id: ObjectId, payload: ExpenseCategoryCreate
    ) -> ExpenseCategoryPublic:
        await self._repo.ensure_default_expense_categories(user_id)
        if await self._repo.find_expense_category_by_name(user_id=user_id, name=payload.name):
            raise AppException(
                code="DUPLICATE_CATEGORY",
                message="An expense category with this name already exists",
                status_code=status.HTTP_409_CONFLICT,
            )

        doc = await self._repo.create_expense_category(
            user_id=user_id,
            name=payload.name,
            description=payload.description,
            icon=payload.icon,
            color=payload.color,
            is_active=payload.is_active,
        )
        return ExpenseCategoryPublic(
            id=str(doc["_id"]),
            name=str(doc["name"]),
            description=doc.get("description"),
            icon=str(doc["icon"]),
            color=str(doc["color"]),
            category_type="expense",
            is_active=bool(doc["is_active"]),
            is_system=False,
            created_at=doc["created_at"],
        )

    async def update_category(
        self, *, user_id: ObjectId, category_id: str, payload: ExpenseCategoryUpdate
    ) -> ExpenseCategoryPublic:
        cat_oid = _parse_oid(category_id, "category_id")
        updates: dict[str, Any] = {}
        if payload.name is not None:
            existing = await self._repo.find_expense_category_by_name(
                user_id=user_id, name=payload.name
            )
            if existing is not None and existing["_id"] != cat_oid:
                raise AppException(
                    code="DUPLICATE_CATEGORY",
                    message="An expense category with this name already exists",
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

        updated = await self._repo.update_expense_category(
            user_id=user_id, category_id=cat_oid, updates=updates
        )
        if updated is None:
            raise AppException(
                code="CATEGORY_NOT_FOUND",
                message="Expense category not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return ExpenseCategoryPublic(
            id=str(updated["_id"]),
            name=str(updated["name"]),
            description=updated.get("description"),
            icon=str(updated.get("icon", "receipt")),
            color=str(updated.get("color", "#B96B65")),
            category_type="expense",
            is_active=bool(updated.get("is_active", True)),
            is_system=bool(updated.get("is_system", False)),
            created_at=updated["created_at"],
        )

    async def delete_category(self, *, user_id: ObjectId, category_id: str) -> None:
        cat_oid = _parse_oid(category_id, "category_id")
        cat = await self._repo.find_expense_category(user_id=user_id, category_id=cat_oid)
        if cat is None:
            raise AppException(
                code="CATEGORY_NOT_FOUND",
                message="Expense category not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if await self._repo.category_in_use(user_id=user_id, category_id=cat_oid):
            raise AppException(
                code="CATEGORY_IN_USE",
                message="Category is referenced by existing transactions or recurring rules",
                status_code=status.HTTP_409_CONFLICT,
            )
        await self._repo.soft_delete_expense_category(user_id=user_id, category_id=cat_oid)

    async def create_expense(self, *, user_id: ObjectId, payload: ExpenseCreate) -> ExpensePublic:
        cat_oid = _parse_oid(payload.category_id, "category_id")
        acct_oid = _parse_oid(payload.account_id, "account_id")

        cat_doc = await self._repo.find_expense_category(user_id=user_id, category_id=cat_oid)
        if cat_doc is None or not bool(cat_doc.get("is_active", True)):
            raise AppException(
                code="INVALID_CATEGORY",
                message="Valid active expense category is required",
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
                message=f"Expense currency must match account currency ({acct_currency})",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        now = datetime.now(UTC)
        doc = {
            "user_id": user_id,
            "type": "expense",
            "status": "posted",
            "is_refund": False,
            "is_deleted": False,
            "deleted_at": None,
            "title": payload.title.strip(),
            "amount_minor": payload.amount_minor,
            "currency": acct_currency,
            "category_id": cat_oid,
            "account_id": acct_oid,
            "payment_method": payload.payment_method,
            "occurred_at": _ensure_utc(payload.occurred_at),
            "merchant": payload.merchant,
            "description": payload.description,
            "notes": payload.notes,
            "reference_number": payload.reference_number,
            "tags": payload.tags,
            "attachments": [],
            "recurring_source_id": None,
            "scheduled_for_utc": None,
            "created_at": now,
            "updated_at": now,
        }
        created = await self._repo.create_expense(doc)
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_expense_public(created, cat_map, acct_map)

    async def get_expense(self, *, user_id: ObjectId, expense_id: str) -> ExpensePublic:
        oid = _parse_oid(expense_id, "expense_id")
        doc = await self._repo.find_expense_by_id(user_id=user_id, expense_id=oid)
        if doc is None:
            raise AppException(
                code="EXPENSE_NOT_FOUND",
                message="Expense transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_expense_public(doc, cat_map, acct_map)

    async def update_expense(
        self, *, user_id: ObjectId, expense_id: str, payload: ExpenseUpdate
    ) -> ExpensePublic:
        oid = _parse_oid(expense_id, "expense_id")
        if await self._repo.find_expense_by_id(user_id=user_id, expense_id=oid) is None:
            raise AppException(
                code="EXPENSE_NOT_FOUND",
                message="Expense transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        updates: dict[str, Any] = {}
        if payload.title is not None:
            updates["title"] = payload.title.strip()
        if payload.amount_minor is not None:
            updates["amount_minor"] = payload.amount_minor
        if payload.category_id is not None:
            cat_oid = _parse_oid(payload.category_id, "category_id")
            if await self._repo.find_expense_category(user_id=user_id, category_id=cat_oid) is None:
                raise AppException(
                    code="INVALID_CATEGORY",
                    message="Valid expense category is required",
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
        if payload.occurred_at is not None:
            updates["occurred_at"] = _ensure_utc(payload.occurred_at)
        if payload.merchant is not None:
            updates["merchant"] = payload.merchant
        if payload.description is not None:
            updates["description"] = payload.description
        if payload.notes is not None:
            updates["notes"] = payload.notes
        if payload.reference_number is not None:
            updates["reference_number"] = payload.reference_number
        if payload.tags is not None:
            updates["tags"] = payload.tags

        updated = await self._repo.update_expense(user_id=user_id, expense_id=oid, updates=updates)
        if updated is None:
            raise AppException(
                code="EXPENSE_NOT_FOUND",
                message="Expense transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_expense_public(updated, cat_map, acct_map)

    async def delete_expense(self, *, user_id: ObjectId, expense_id: str) -> None:
        oid = _parse_oid(expense_id, "expense_id")
        deleted = await self._repo.soft_delete_expense(user_id=user_id, expense_id=oid)
        if not deleted:
            raise AppException(
                code="EXPENSE_NOT_FOUND",
                message="Expense transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    async def upload_attachment(
        self,
        *,
        user_id: ObjectId,
        expense_id: str,
        filename: str,
        content_type: str | None,
        data: bytes,
    ) -> ExpenseAttachmentPublic:
        oid = _parse_oid(expense_id, "expense_id")
        if await self._repo.find_expense_by_id(user_id=user_id, expense_id=oid) is None:
            raise AppException(
                code="EXPENSE_NOT_FOUND",
                message="Expense transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        stored = self._storage.validate_and_store(
            user_id=str(user_id),
            original_filename=filename,
            declared_content_type=content_type,
            data=data,
        )
        now = datetime.now(UTC)
        att_doc = {
            "attachment_id": stored.attachment_id,
            "storage_key": stored.storage_key,
            "original_filename": stored.original_filename,
            "mime_type": stored.mime_type,
            "size_bytes": stored.size_bytes,
            "uploaded_at": now,
        }
        await self._repo.add_attachment_metadata(
            user_id=user_id, expense_id=oid, attachment_doc=att_doc
        )
        return ExpenseAttachmentPublic(
            attachment_id=stored.attachment_id,
            original_filename=stored.original_filename,
            mime_type=stored.mime_type,
            size_bytes=stored.size_bytes,
            uploaded_at=now,
        )

    async def list_attachments(
        self, *, user_id: ObjectId, expense_id: str
    ) -> list[ExpenseAttachmentPublic]:
        expense = await self.get_expense(user_id=user_id, expense_id=expense_id)
        return expense.attachments

    async def download_attachment(
        self, *, user_id: ObjectId, expense_id: str, attachment_id: str
    ) -> tuple[bytes, str, str]:
        oid = _parse_oid(expense_id, "expense_id")
        doc = await self._repo.find_expense_by_id(user_id=user_id, expense_id=oid)
        if doc is None:
            raise AppException(
                code="EXPENSE_NOT_FOUND",
                message="Expense transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        for att in doc.get("attachments") or []:
            if str(att.get("attachment_id")) == attachment_id:
                content = self._storage.read_bytes(str(att["storage_key"]))
                return content, str(att["mime_type"]), str(att["original_filename"])
        raise AppException(
            code="ATTACHMENT_NOT_FOUND",
            message="Attachment not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    async def delete_attachment(
        self, *, user_id: ObjectId, expense_id: str, attachment_id: str
    ) -> None:
        oid = _parse_oid(expense_id, "expense_id")
        doc = await self._repo.find_expense_by_id(user_id=user_id, expense_id=oid)
        if doc is None:
            raise AppException(
                code="EXPENSE_NOT_FOUND",
                message="Expense transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        target = next(
            (
                a
                for a in (doc.get("attachments") or [])
                if str(a.get("attachment_id")) == attachment_id
            ),
            None,
        )
        if target is None:
            raise AppException(
                code="ATTACHMENT_NOT_FOUND",
                message="Attachment not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        self._storage.delete(str(target["storage_key"]))
        await self._repo.remove_attachment_metadata(
            user_id=user_id, expense_id=oid, attachment_id=attachment_id
        )

    async def list_expenses(
        self,
        *,
        user_id: ObjectId,
        q: str | None = None,
        category_id: str | None = None,
        account_id: str | None = None,
        payment_method: str | None = None,
        tag: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        min_amount_minor: int | None = None,
        max_amount_minor: int | None = None,
        sort_by: str = "occurred_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> ExpenseListResponse:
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

        docs, total = await self._repo.list_expenses(
            user_id=user_id,
            q=q,
            category_id=cat_oid,
            account_id=acct_oid,
            payment_method=payment_method,
            tag=tag,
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
        items = [self._to_expense_public(d, cat_map, acct_map) for d in docs]
        total_pages = max(1, ceil(total / page_size)) if total > 0 else 1
        return ExpenseListResponse(
            items=items,
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=total_pages,
        )

    async def get_summary(
        self, *, user_id: ObjectId, now_utc: datetime | None = None
    ) -> ExpenseSummaryResponse:
        prefs = await self._repo.get_user_preferences(user_id)
        currency = prefs["default_currency"]
        tz = ZoneInfo(prefs["timezone"])
        ref_utc = _ensure_utc(now_utc or datetime.now(UTC))
        local_now = ref_utc.astimezone(tz)

        today_str = local_now.strftime("%Y-%m-%d")
        cur_ym = f"{local_now.year:04d}-{local_now.month:02d}"
        prev_y, prev_m = (
            (local_now.year - 1, 12)
            if local_now.month == 1
            else (local_now.year, local_now.month - 1)
        )
        prev_ym = f"{prev_y:04d}-{prev_m:02d}"

        rows = await self._repo.list_posted_expenses_and_refunds(user_id=user_id, currency=currency)
        cat_map, _ = await self._lookup_maps(user_id)

        gross_total = 0
        refund_total = 0
        today_net = 0
        cur_month_net = 0
        prev_month_net = 0
        by_category: dict[ObjectId | None, int] = {}

        for row in rows:
            amt = int(row["amount_minor"])
            is_ref = bool(row.get("is_refund", False)) and row.get("type") == "income"
            signed = -amt if is_ref else amt

            if is_ref:
                refund_total += amt
            else:
                gross_total += amt

            occ = _ensure_utc(row["occurred_at"]).astimezone(tz)
            if occ.strftime("%Y-%m-%d") == today_str:
                today_net += signed
            ym = f"{occ.year:04d}-{occ.month:02d}"
            if ym == cur_ym:
                cur_month_net += signed
            elif ym == prev_ym:
                prev_month_net += signed

            cid = row.get("category_id")
            by_category[cid] = by_category.get(cid, 0) + signed

        total_net = max(0, gross_total - refund_total)
        today_net = max(0, today_net)
        cur_month_net = max(0, cur_month_net)
        prev_month_net = max(0, prev_month_net)
        avg_daily = cur_month_net // max(1, local_now.day)

        highest_cat: str | None = None
        highest_amt = 0
        positive_cats = {k: v for k, v in by_category.items() if v > 0}
        if positive_cats:
            top_cid, highest_amt = max(positive_cats.items(), key=lambda kv: kv[1])
            highest_cat = (
                str(cat_map[top_cid]["name"]) if top_cid and top_cid in cat_map else "Uncategorized"
            )

        mom: float | None = None
        if prev_month_net > 0:
            delta = cur_month_net - prev_month_net
            pct = (Decimal(delta) * Decimal(100)) / Decimal(prev_month_net)
            mom = float(pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))

        return ExpenseSummaryResponse(
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            total_expenses_minor=total_net,
            today_expenses_minor=today_net,
            current_month_expenses_minor=cur_month_net,
            previous_month_expenses_minor=prev_month_net,
            average_daily_spending_minor=avg_daily,
            highest_spending_category=highest_cat,
            highest_spending_category_minor=highest_amt,
            month_over_month_percent=mom,
        )

    async def get_analytics(self, *, user_id: ObjectId) -> ExpenseAnalyticsResponse:
        prefs = await self._repo.get_user_preferences(user_id)
        currency = prefs["default_currency"]
        tz = ZoneInfo(prefs["timezone"])

        rows = await self._repo.list_posted_expenses_and_refunds(user_id=user_id, currency=currency)
        cat_map, acct_map = await self._lookup_maps(user_id)

        daily: dict[str, int] = {}
        weekly: dict[str, int] = {}
        monthly: dict[str, int] = {}
        yearly: dict[str, int] = {}
        by_cat: dict[ObjectId | None, int] = {}
        by_acct: dict[ObjectId, int] = {}
        by_method: dict[str, int] = {}

        for row in rows:
            amt = int(row["amount_minor"])
            is_ref = bool(row.get("is_refund", False)) and row.get("type") == "income"
            signed = -amt if is_ref else amt
            occ = _ensure_utc(row["occurred_at"]).astimezone(tz)

            d_key = occ.strftime("%Y-%m-%d")
            w_key = occ.strftime("%G-W%V")
            m_key = occ.strftime("%Y-%m")
            y_key = occ.strftime("%Y")

            daily[d_key] = daily.get(d_key, 0) + signed
            weekly[w_key] = weekly.get(w_key, 0) + signed
            monthly[m_key] = monthly.get(m_key, 0) + signed
            yearly[y_key] = yearly.get(y_key, 0) + signed

            cid = row.get("category_id")
            by_cat[cid] = by_cat.get(cid, 0) + signed
            aid = row["account_id"]
            by_acct[aid] = by_acct.get(aid, 0) + signed
            if not is_ref:
                pm = str(row.get("payment_method", "other"))
                by_method[pm] = by_method.get(pm, 0) + amt

        total_net = sum(max(0, v) for v in by_cat.values())

        def _build_series(bucket_map: dict[str, int], limit: int) -> list[ExpenseSeriesPoint]:
            return [
                ExpenseSeriesPoint(bucket=k, label=k, amount_minor=max(0, v))
                for k, v in sorted(bucket_map.items())[-limit:]
            ]

        cat_items = [
            ExpenseBreakdownItem(
                key=str(cid) if cid else "uncategorized",
                label=str(cat_map[cid]["name"]) if cid and cid in cat_map else "Uncategorized",
                color=(
                    str(cat_map[cid].get("color", "#B96B65"))
                    if cid and cid in cat_map
                    else _BREAKDOWN_COLORS[idx % len(_BREAKDOWN_COLORS)]
                ),
                amount_minor=amt,
                percentage=_round_percent(amt, total_net),
            )
            for idx, (cid, amt) in enumerate(
                sorted(
                    ((k, v) for k, v in by_cat.items() if v > 0), key=lambda kv: kv[1], reverse=True
                )
            )
        ]

        acct_items = [
            ExpenseBreakdownItem(
                key=str(aid),
                label=str(acct_map[aid]["name"]) if aid in acct_map else "Account",
                color=_BREAKDOWN_COLORS[idx % len(_BREAKDOWN_COLORS)],
                amount_minor=amt,
                percentage=_round_percent(amt, total_net),
            )
            for idx, (aid, amt) in enumerate(
                sorted(
                    ((k, v) for k, v in by_acct.items() if v > 0),
                    key=lambda kv: kv[1],
                    reverse=True,
                )
            )
        ]

        method_total = sum(by_method.values())
        method_items = [
            ExpenseBreakdownItem(
                key=pm,
                label=pm.replace("_", " ").title(),
                color=_BREAKDOWN_COLORS[idx % len(_BREAKDOWN_COLORS)],
                amount_minor=amt,
                percentage=_round_percent(amt, method_total),
            )
            for idx, (pm, amt) in enumerate(
                sorted(by_method.items(), key=lambda kv: kv[1], reverse=True)
            )
        ]

        return ExpenseAnalyticsResponse(
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            daily_series=_build_series(daily, 30),
            weekly_series=_build_series(weekly, 12),
            monthly_series=_build_series(monthly, 12),
            yearly_series=_build_series(yearly, 10),
            category_spending=cat_items,
            account_spending=acct_items,
            payment_method_distribution=method_items,
        )

    def _to_recurring_public(
        self,
        doc: dict[str, Any],
        cat_map: dict[ObjectId, dict[str, Any]],
        acct_map: dict[ObjectId, dict[str, Any]],
        occurrences: list[dict[str, Any]],
    ) -> RecurringExpensePublic:
        cat_oid = doc["category_id"]
        acct_oid = doc["account_id"]
        currency = str(doc.get("currency", "USD")).upper()
        occ_list = [
            RecurringOccurrencePublic(
                id=str(o["_id"]),
                recurring_id=str(o["recurring_id"]),
                scheduled_for_utc=o["scheduled_for_utc"],
                amount_minor=int(o["amount_minor"]),
                currency=str(o["currency"]),
                status=o["status"],
                transaction_id=str(o["transaction_id"]) if o.get("transaction_id") else None,
            )
            for o in occurrences
            if o["recurring_id"] == doc["_id"]
        ]

        return RecurringExpensePublic(
            id=str(doc["_id"]),
            title=str(doc["title"]),
            amount_minor=int(doc["amount_minor"]),
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            category_id=str(cat_oid),
            category_name=str(cat_map[cat_oid]["name"]) if cat_oid in cat_map else "Category",
            account_id=str(acct_oid),
            account_name=str(acct_map[acct_oid]["name"]) if acct_oid in acct_map else "Account",
            payment_method=doc.get("payment_method", "debit_card"),
            merchant=doc.get("merchant"),
            frequency=RecurringFrequency(str(doc["frequency"])),
            custom_interval_days=int(doc.get("custom_interval_days", 1)),
            start_date=doc["start_date"],
            next_occurrence=doc["next_occurrence"],
            end_date=doc.get("end_date"),
            reminder_days_before=int(doc.get("reminder_days_before", 2)),
            auto_pay=bool(doc.get("auto_pay", False)),
            status=doc.get("status", "active"),
            description=doc.get("description"),
            due_occurrences=occ_list,
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    async def create_recurring(
        self, *, user_id: ObjectId, payload: RecurringExpenseCreate
    ) -> RecurringExpensePublic:
        cat_oid = _parse_oid(payload.category_id, "category_id")
        acct_oid = _parse_oid(payload.account_id, "account_id")

        if await self._repo.find_expense_category(user_id=user_id, category_id=cat_oid) is None:
            raise AppException(
                code="INVALID_CATEGORY",
                message="Valid expense category is required",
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
            "type": "expense",
            "title": payload.title.strip(),
            "amount_minor": payload.amount_minor,
            "currency": str(acct_doc.get("currency", "USD")).upper(),
            "category_id": cat_oid,
            "account_id": acct_oid,
            "payment_method": payload.payment_method,
            "merchant": payload.merchant,
            "frequency": payload.frequency.value,
            "custom_interval_days": payload.custom_interval_days,
            "start_date": start_utc,
            "next_occurrence": start_utc,
            "end_date": end_utc,
            "reminder_days_before": payload.reminder_days_before,
            "auto_pay": payload.auto_pay,
            "status": payload.status,
            "is_active": payload.status == "active",
            "last_run_at": None,
            "is_deleted": False,
            "deleted_at": None,
            "description": payload.description,
            "created_at": now,
            "updated_at": now,
        }
        created = await self._repo.create_recurring_expense(doc)
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_recurring_public(created, cat_map, acct_map, [])

    async def list_recurring(self, *, user_id: ObjectId) -> list[RecurringExpensePublic]:
        docs = await self._repo.list_recurring_expenses(user_id)
        occurrences = await self._repo.list_occurrences_for_user(user_id)
        cat_map, acct_map = await self._lookup_maps(user_id)
        return [self._to_recurring_public(d, cat_map, acct_map, occurrences) for d in docs]

    async def update_recurring(
        self, *, user_id: ObjectId, recurring_id: str, payload: RecurringExpenseUpdate
    ) -> RecurringExpensePublic:
        oid = _parse_oid(recurring_id, "recurring_id")
        updates: dict[str, Any] = {}
        if payload.title is not None:
            updates["title"] = payload.title.strip()
        if payload.amount_minor is not None:
            updates["amount_minor"] = payload.amount_minor
        if payload.category_id is not None:
            cat_oid = _parse_oid(payload.category_id, "category_id")
            if await self._repo.find_expense_category(user_id=user_id, category_id=cat_oid) is None:
                raise AppException(
                    code="INVALID_CATEGORY",
                    message="Valid expense category is required",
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
        if payload.merchant is not None:
            updates["merchant"] = payload.merchant
        if payload.frequency is not None:
            updates["frequency"] = payload.frequency.value
        if payload.custom_interval_days is not None:
            updates["custom_interval_days"] = payload.custom_interval_days
        if payload.end_date is not None:
            updates["end_date"] = _ensure_utc(payload.end_date)
        if payload.reminder_days_before is not None:
            updates["reminder_days_before"] = payload.reminder_days_before
        if payload.auto_pay is not None:
            updates["auto_pay"] = payload.auto_pay
        if payload.status is not None:
            updates["status"] = payload.status
            updates["is_active"] = payload.status == "active"
        if payload.description is not None:
            updates["description"] = payload.description

        updated = await self._repo.update_recurring_expense(
            user_id=user_id, recurring_id=oid, updates=updates
        )
        if updated is None:
            raise AppException(
                code="RECURRING_NOT_FOUND",
                message="Recurring expense schedule not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        occurrences = await self._repo.list_occurrences_for_user(user_id)
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_recurring_public(updated, cat_map, acct_map, occurrences)

    async def delete_recurring(self, *, user_id: ObjectId, recurring_id: str) -> None:
        oid = _parse_oid(recurring_id, "recurring_id")
        deleted = await self._repo.soft_delete_recurring_expense(user_id=user_id, recurring_id=oid)
        if not deleted:
            raise AppException(
                code="RECURRING_NOT_FOUND",
                message="Recurring expense schedule not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    async def pay_due_occurrence(
        self, *, user_id: ObjectId, recurring_id: str, occurrence_id: str
    ) -> ExpensePublic:
        rec_oid = _parse_oid(recurring_id, "recurring_id")
        occ_oid = _parse_oid(occurrence_id, "occurrence_id")

        rule = await self._repo.find_recurring_by_id(user_id=user_id, recurring_id=rec_oid)
        if rule is None:
            raise AppException(
                code="RECURRING_NOT_FOUND",
                message="Recurring expense schedule not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        occ = await self._repo.find_occurrence(
            user_id=user_id, recurring_id=rec_oid, occurrence_id=occ_oid
        )
        if occ is None:
            raise AppException(
                code="OCCURRENCE_NOT_FOUND",
                message="Scheduled occurrence not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if occ["status"] == "paid":
            raise AppException(
                code="ALREADY_PAID",
                message="This occurrence has already been paid",
                status_code=status.HTTP_409_CONFLICT,
            )

        now = datetime.now(UTC)
        scheduled_utc = _ensure_utc(occ["scheduled_for_utc"])
        tx_doc: dict[str, Any] = {
            "user_id": user_id,
            "type": "expense",
            "status": "posted",
            "is_refund": False,
            "is_deleted": False,
            "deleted_at": None,
            "title": str(rule["title"]),
            "amount_minor": int(occ["amount_minor"]),
            "currency": str(occ["currency"]),
            "category_id": rule["category_id"],
            "account_id": rule["account_id"],
            "payment_method": rule.get("payment_method", "debit_card"),
            "occurred_at": scheduled_utc,
            "merchant": rule.get("merchant"),
            "description": rule.get("description"),
            "notes": "Paid from recurring expense schedule",
            "reference_number": None,
            "tags": [],
            "attachments": [],
            "recurring_source_id": rule["_id"],
            "scheduled_for_utc": scheduled_utc,
            "created_at": now,
            "updated_at": now,
        }
        tx_id = await self._repo.insert_recurring_tx_idempotent(tx_doc)
        if tx_id is None:
            raise AppException(
                code="DUPLICATE_OCCURRENCE",
                message="This occurrence has already been posted",
                status_code=status.HTTP_409_CONFLICT,
            )
        await self._repo.mark_occurrence_status(
            occurrence_id=occ_oid,
            expected_statuses=["due", "scheduled", "failed"],
            new_status="paid",
            transaction_id=tx_id,
        )
        created = await self._repo.find_expense_by_id(user_id=user_id, expense_id=tx_id)
        assert created is not None
        cat_map, acct_map = await self._lookup_maps(user_id)
        return self._to_expense_public(created, cat_map, acct_map)

    async def skip_due_occurrence(
        self, *, user_id: ObjectId, recurring_id: str, occurrence_id: str
    ) -> None:
        rec_oid = _parse_oid(recurring_id, "recurring_id")
        occ_oid = _parse_oid(occurrence_id, "occurrence_id")
        occ = await self._repo.find_occurrence(
            user_id=user_id, recurring_id=rec_oid, occurrence_id=occ_oid
        )
        if occ is None:
            raise AppException(
                code="OCCURRENCE_NOT_FOUND",
                message="Scheduled occurrence not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        updated = await self._repo.mark_occurrence_status(
            occurrence_id=occ_oid,
            expected_statuses=["due", "scheduled"],
            new_status="skipped",
        )
        if updated is None:
            raise AppException(
                code="INVALID_OCCURRENCE_TRANSITION",
                message="Occurrence cannot be skipped from its current status",
                status_code=status.HTTP_409_CONFLICT,
            )

    async def process_due_recurring_expenses(
        self, *, now_utc: datetime | None = None
    ) -> tuple[int, int]:
        """
        Process due recurring expense schedules.
        Returns (due_occurrences_created, auto_paid_transactions_created).
        Scheduled/due occurrences NEVER affect balances until paid.
        """
        ref_utc = _ensure_utc(now_utc or datetime.now(UTC))
        due_rules = await self._repo.list_due_recurring_expenses(ref_utc)
        due_created = 0
        paid_created = 0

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
            occ_doc: dict[str, Any] = {
                "user_id": user_id,
                "recurring_id": rule["_id"],
                "scheduled_for_utc": scheduled_utc,
                "amount_minor": int(rule["amount_minor"]),
                "currency": str(rule.get("currency", "USD")).upper(),
                "status": "due",
                "transaction_id": None,
                "created_at": now,
                "updated_at": now,
            }
            created_occ = await self._repo.upsert_occurrence_idempotent(occ_doc)
            if created_occ is not None:
                due_created += 1

            if bool(rule.get("auto_pay", False)) and created_occ is not None:
                tx_doc: dict[str, Any] = {
                    "user_id": user_id,
                    "type": "expense",
                    "status": "posted",
                    "is_refund": False,
                    "is_deleted": False,
                    "deleted_at": None,
                    "title": str(rule["title"]),
                    "amount_minor": int(rule["amount_minor"]),
                    "currency": str(rule.get("currency", "USD")).upper(),
                    "category_id": rule["category_id"],
                    "account_id": rule["account_id"],
                    "payment_method": rule.get("payment_method", "debit_card"),
                    "occurred_at": scheduled_utc,
                    "merchant": rule.get("merchant"),
                    "description": rule.get("description"),
                    "notes": "Auto-paid from recurring expense schedule",
                    "reference_number": None,
                    "tags": [],
                    "attachments": [],
                    "recurring_source_id": rule["_id"],
                    "scheduled_for_utc": scheduled_utc,
                    "created_at": now,
                    "updated_at": now,
                }
                tx_id = await self._repo.insert_recurring_tx_idempotent(tx_doc)
                if tx_id is not None:
                    paid_created += 1
                    await self._repo.mark_occurrence_status(
                        occurrence_id=created_occ["_id"],
                        expected_statuses=["due"],
                        new_status="paid",
                        transaction_id=tx_id,
                    )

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

        return due_created, paid_created
