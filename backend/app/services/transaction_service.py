import csv
import io
import re
from datetime import UTC, date, datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import status

from app.core.currency import get_currency_exponent
from app.core.exceptions import AppException
from app.repositories.transaction_repository import TransactionRepository
from app.schemas.transactions import (
    BulkActionFailure,
    BulkActionRequest,
    BulkActionResponse,
    SavedFilterCreate,
    SavedFilterDefinition,
    SavedFilterPublic,
    SavedFilterUpdate,
    TransactionAttachmentMeta,
    TransactionAuditEntry,
    TransactionDatePreset,
    TransactionDetailResponse,
    TransactionListResponse,
    TransactionPublic,
    TransactionReverseRequest,
    TransactionSummaryResponse,
    TransactionUpdate,
)
from app.utils.date_ranges import validate_timezone


def _parse_oid(raw: str, label: str = "identifier") -> ObjectId:
    if not ObjectId.is_valid(raw):
        raise AppException(
            code="INVALID_ID",
            message=f"Invalid {label}",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return ObjectId(raw)


def _csv_safe(value: object) -> str:
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{text}"
    return text


def _resolve_tx_date_range(
    *,
    preset: TransactionDatePreset,
    start_date: date | None,
    end_date: date | None,
    tz_name: str,
    week_starts_on: str,
    now_utc: datetime,
) -> tuple[datetime | None, datetime | None]:
    if preset == "all" and start_date is None and end_date is None:
        return None, None

    tz = validate_timezone(tz_name)
    today = now_utc.astimezone(tz).date()

    def _to_utc_bounds(s: date, e: date) -> tuple[datetime, datetime]:
        s_local = datetime(s.year, s.month, s.day, 0, 0, 0, tzinfo=tz)
        e_next = e + timedelta(days=1)
        e_local = datetime(e_next.year, e_next.month, e_next.day, 0, 0, 0, tzinfo=tz)
        return s_local.astimezone(UTC), e_local.astimezone(UTC)

    if preset == "custom" or (start_date is not None or end_date is not None):
        if start_date is None or end_date is None:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="Both start_date and end_date are required for custom range",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if end_date < start_date:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="end_date must not precede start_date",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return _to_utc_bounds(start_date, end_date)

    if preset == "today":
        return _to_utc_bounds(today, today)
    if preset == "yesterday":
        y = today - timedelta(days=1)
        return _to_utc_bounds(y, y)
    if preset == "last_7_days":
        return _to_utc_bounds(today - timedelta(days=6), today)
    if preset == "last_30_days":
        return _to_utc_bounds(today - timedelta(days=29), today)
    if preset == "this_week":
        start_wd = 6 if week_starts_on == "sunday" else 0
        days_since = (today.weekday() - start_wd) % 7
        w_start = today - timedelta(days=days_since)
        return _to_utc_bounds(w_start, w_start + timedelta(days=6))
    if preset == "last_week":
        start_wd = 6 if week_starts_on == "sunday" else 0
        days_since = (today.weekday() - start_wd) % 7
        this_w_start = today - timedelta(days=days_since)
        last_w_start = this_w_start - timedelta(days=7)
        return _to_utc_bounds(last_w_start, this_w_start - timedelta(days=1))
    if preset == "this_month":
        m_start = today.replace(day=1)
        if today.month == 12:
            m_end = date(today.year, 12, 31)
        else:
            m_end = date(today.year, today.month + 1, 1) - timedelta(days=1)
        return _to_utc_bounds(m_start, m_end)
    if preset == "last_month":
        this_m_start = today.replace(day=1)
        last_m_end = this_m_start - timedelta(days=1)
        last_m_start = last_m_end.replace(day=1)
        return _to_utc_bounds(last_m_start, last_m_end)
    if preset == "this_year":
        return _to_utc_bounds(date(today.year, 1, 1), date(today.year, 12, 31))

    return None, None


class TransactionService:
    """Unified transaction querying, filtering, editing, reversal, bulk ops, and saved filters."""

    def __init__(self, repo: TransactionRepository) -> None:
        self._repo = repo

    def _to_public(
        self,
        doc: dict[str, Any],
        cat_map: dict[ObjectId, dict[str, Any]],
        acct_map: dict[ObjectId, dict[str, Any]],
    ) -> TransactionPublic:
        tx_type = doc["type"]
        is_refund = bool(doc.get("is_refund", False))
        is_reversal = bool(doc.get("is_reversal", False)) or doc.get("status") == "reversed"
        is_adjustment = bool(doc.get("is_adjustment", False))

        if is_reversal:
            display_kind: Any = "reversal"
        elif is_refund:
            display_kind = "refund"
        elif is_adjustment:
            display_kind = "adjustment"
        else:
            display_kind = tx_type

        cat_oid = doc.get("category_id")
        cat_doc = cat_map.get(cat_oid) if cat_oid else None
        acct_oid = doc.get("account_id")
        acct_doc = acct_map.get(acct_oid) if acct_oid else None
        currency = str(doc.get("currency", "USD")).upper()

        raw_attachments = doc.get("attachments", [])
        attachments = [
            TransactionAttachmentMeta(
                id=str(a.get("id", "")),
                filename=str(a.get("filename", "attachment")),
                content_type=str(a.get("content_type", "application/octet-stream")),
                size_bytes=int(a.get("size_bytes", 0)),
                uploaded_at=a.get("uploaded_at"),
            )
            for a in raw_attachments
            if isinstance(a, dict)
        ]

        counterparty_oid = doc.get("counterparty_account_id")
        counterparty_doc = acct_map.get(counterparty_oid) if counterparty_oid else None

        return TransactionPublic(
            id=str(doc["_id"]),
            title=str(doc.get("title", "Transaction")),
            type=tx_type,
            display_kind=display_kind,
            amount_minor=int(doc["amount_minor"]),
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            category_id=str(cat_oid) if cat_oid else None,
            category_name=str(cat_doc.get("name", "Uncategorized"))
            if cat_doc
            else ("Transfer" if tx_type == "transfer" else "Uncategorized"),
            category_color=str(cat_doc.get("color", "#577A62")) if cat_doc else "#577A62",
            account_id=str(acct_oid) if acct_oid else None,
            account_name=str(acct_doc.get("name", "Account")) if acct_doc else "Account",
            transfer_group_id=str(doc["transfer_group_id"])
            if doc.get("transfer_group_id")
            else None,
            transfer_direction=doc.get("transfer_direction"),
            counterparty_account_id=str(counterparty_oid) if counterparty_oid else None,
            counterparty_account_name=str(counterparty_doc.get("name"))
            if counterparty_doc
            else None,
            is_refund=is_refund,
            refund_of_id=str(doc["refund_of_id"]) if doc.get("refund_of_id") else None,
            reversal_of_id=str(doc["reversal_of_id"]) if doc.get("reversal_of_id") else None,
            is_adjustment=is_adjustment,
            payment_method=doc.get("payment_method"),
            status=doc.get("status", "posted"),
            is_archived=bool(doc.get("is_archived", False)),
            merchant=doc.get("merchant"),
            description=doc.get("description"),
            notes=doc.get("notes"),
            reference_number=doc.get("reference_number"),
            tags=list(doc.get("tags", [])),
            attachments_count=len(attachments),
            attachments=attachments,
            occurred_at=doc["occurred_at"],
            created_at=doc.get("created_at", doc["occurred_at"]),
            updated_at=doc.get("updated_at", doc["occurred_at"]),
        )

    def _compute_summary(
        self,
        *,
        rows: list[dict[str, Any]],
        target_currency: str,
    ) -> TransactionSummaryResponse:
        currencies = sorted({str(r.get("currency", target_currency)).upper() for r in rows})
        effective_currency = (
            target_currency.upper() if target_currency else (currencies[0] if currencies else "USD")
        )
        scoped = [r for r in rows if str(r.get("currency", "")).upper() == effective_currency]

        total_income = 0
        gross_expense = 0
        refund_total = 0
        total_transfers = 0
        expense_amounts: list[int] = []
        income_amounts: list[int] = []

        for r in scoped:
            if r.get("status") != "posted":
                continue
            amt = int(r.get("amount_minor", 0))
            tx_type = r.get("type")
            is_refund = bool(r.get("is_refund", False))
            if tx_type == "income":
                if is_refund:
                    refund_total += amt
                else:
                    total_income += amt
                    income_amounts.append(amt)
            elif tx_type == "expense":
                gross_expense += amt
                expense_amounts.append(amt)
            elif tx_type == "transfer" and r.get("transfer_direction") != "in":
                total_transfers += amt

        total_expenses = max(0, gross_expense - refund_total)
        avg_expense = int(sum(expense_amounts) // len(expense_amounts)) if expense_amounts else 0

        return TransactionSummaryResponse(
            currency=effective_currency,
            minor_unit_exponent=get_currency_exponent(effective_currency),
            total_income_minor=total_income,
            total_expenses_minor=total_expenses,
            net_cash_flow_minor=total_income - total_expenses,
            total_transfers_minor=total_transfers,
            transaction_count=len(rows),
            average_expense_minor=avg_expense,
            largest_expense_minor=max(expense_amounts) if expense_amounts else 0,
            largest_income_minor=max(income_amounts) if income_amounts else 0,
            multi_currency_warning=len(currencies) > 1,
            currencies_present=currencies,
        )

    async def _build_query_from_params(
        self,
        *,
        user_id: ObjectId,
        date_preset: TransactionDatePreset = "all",
        start_date: date | None = None,
        end_date: date | None = None,
        kind: str = "all",
        category_id: str | None = None,
        account_id: str | None = None,
        payment_method: str | None = None,
        tx_status: str | None = None,
        currency: str | None = None,
        merchant: str | None = None,
        tag: str | None = None,
        min_amount_minor: int | None = None,
        max_amount_minor: int | None = None,
        exact_amount_minor: int | None = None,
        include_archived: bool = False,
        q: str | None = None,
    ) -> tuple[dict[str, Any], str]:
        prefs = await self._repo.get_user_preferences(user_id)
        start_utc, end_utc = _resolve_tx_date_range(
            preset=date_preset,
            start_date=start_date,
            end_date=end_date,
            tz_name=prefs["timezone"],
            week_starts_on=prefs["week_starts_on"],
            now_utc=datetime.now(UTC),
        )

        cat_oid = _parse_oid(category_id, "category_id") if category_id else None
        acct_oid = _parse_oid(account_id, "account_id") if account_id else None

        search_cat_ids: list[ObjectId] = []
        search_acct_ids: list[ObjectId] = []
        cleaned_q = q.strip() if q else None
        if cleaned_q:
            escaped = re.escape(cleaned_q)
            search_cat_ids = await self._repo.find_matching_category_ids_by_name(
                user_id=user_id, escaped_regex=escaped
            )
            search_acct_ids = await self._repo.find_matching_account_ids_by_name(
                user_id=user_id, escaped_regex=escaped
            )

        query = self._repo.build_filter_query(
            user_id=user_id,
            start_utc=start_utc,
            end_utc=end_utc,
            kind=kind,
            category_id=cat_oid,
            account_id=acct_oid,
            payment_method=payment_method,
            tx_status=tx_status,
            currency=currency,
            merchant=merchant,
            tag=tag,
            min_amount_minor=min_amount_minor,
            max_amount_minor=max_amount_minor,
            exact_amount_minor=exact_amount_minor,
            include_archived=include_archived,
            search_q=cleaned_q,
            search_cat_ids=search_cat_ids,
            search_acct_ids=search_acct_ids,
        )
        target_currency = (currency or prefs["default_currency"]).upper()
        return query, target_currency

    async def list_transactions(
        self,
        *,
        user_id: ObjectId,
        date_preset: TransactionDatePreset = "all",
        start_date: date | None = None,
        end_date: date | None = None,
        kind: str = "all",
        category_id: str | None = None,
        account_id: str | None = None,
        payment_method: str | None = None,
        tx_status: str | None = None,
        currency: str | None = None,
        merchant: str | None = None,
        tag: str | None = None,
        min_amount_minor: int | None = None,
        max_amount_minor: int | None = None,
        exact_amount_minor: int | None = None,
        include_archived: bool = False,
        q: str | None = None,
        sort: str = "newest",
        page: int = 1,
        page_size: int = 20,
    ) -> TransactionListResponse:
        query, target_currency = await self._build_query_from_params(
            user_id=user_id,
            date_preset=date_preset,
            start_date=start_date,
            end_date=end_date,
            kind=kind,
            category_id=category_id,
            account_id=account_id,
            payment_method=payment_method,
            tx_status=tx_status,
            currency=currency,
            merchant=merchant,
            tag=tag,
            min_amount_minor=min_amount_minor,
            max_amount_minor=max_amount_minor,
            exact_amount_minor=exact_amount_minor,
            include_archived=include_archived,
            q=q,
        )

        docs, total_items = await self._repo.list_transactions(
            query=query, sort_key=sort, page=page, page_size=page_size
        )
        summary_rows = await self._repo.list_all_matching_for_summary(query=query)
        summary = self._compute_summary(rows=summary_rows, target_currency=target_currency)

        cat_ids = list({d["category_id"] for d in docs if d.get("category_id")})
        acct_ids = list(
            {d["account_id"] for d in docs if d.get("account_id")}
            | {d["counterparty_account_id"] for d in docs if d.get("counterparty_account_id")}
        )
        cat_map = await self._repo.lookup_categories_map(user_id=user_id, category_ids=cat_ids)
        acct_map = await self._repo.lookup_accounts_map(user_id=user_id, account_ids=acct_ids)

        items = [self._to_public(d, cat_map, acct_map) for d in docs]
        total_pages = max(1, (total_items + page_size - 1) // page_size)
        next_cursor = items[-1].id if page < total_pages and items else None

        return TransactionListResponse(
            items=items,
            summary=summary,
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
            next_cursor=next_cursor,
        )

    async def get_summary(
        self,
        *,
        user_id: ObjectId,
        date_preset: TransactionDatePreset = "all",
        start_date: date | None = None,
        end_date: date | None = None,
        kind: str = "all",
        category_id: str | None = None,
        account_id: str | None = None,
        currency: str | None = None,
        q: str | None = None,
    ) -> TransactionSummaryResponse:
        query, target_currency = await self._build_query_from_params(
            user_id=user_id,
            date_preset=date_preset,
            start_date=start_date,
            end_date=end_date,
            kind=kind,
            category_id=category_id,
            account_id=account_id,
            currency=currency,
            q=q,
        )
        rows = await self._repo.list_all_matching_for_summary(query=query)
        return self._compute_summary(rows=rows, target_currency=target_currency)

    async def get_transaction_detail(
        self, *, user_id: ObjectId, transaction_id: str
    ) -> TransactionDetailResponse:
        oid = _parse_oid(transaction_id, "transaction_id")
        doc = await self._repo.find_transaction_by_id(user_id=user_id, transaction_id=oid)
        if doc is None:
            raise AppException(
                code="TRANSACTION_NOT_FOUND",
                message="Transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        related_doc: dict[str, Any] | None = None
        if doc.get("type") == "transfer" and doc.get("transfer_group_id"):
            related_doc = await self._repo.find_transfer_pair_account(
                user_id=user_id,
                transfer_group_id=doc["transfer_group_id"],
                exclude_tx_id=oid,
            )
        elif doc.get("refund_of_id"):
            related_doc = await self._repo.find_transaction_by_id(
                user_id=user_id, transaction_id=doc["refund_of_id"]
            )
        elif doc.get("reversal_of_id"):
            related_doc = await self._repo.find_transaction_by_id(
                user_id=user_id, transaction_id=doc["reversal_of_id"]
            )

        docs_to_map = [doc] + ([related_doc] if related_doc else [])
        cat_ids = list({d["category_id"] for d in docs_to_map if d.get("category_id")})
        acct_ids = list(
            {d["account_id"] for d in docs_to_map if d.get("account_id")}
            | {
                d["counterparty_account_id"]
                for d in docs_to_map
                if d.get("counterparty_account_id")
            }
        )
        cat_map = await self._repo.lookup_categories_map(user_id=user_id, category_ids=cat_ids)
        acct_map = await self._repo.lookup_accounts_map(user_id=user_id, account_ids=acct_ids)

        audit_docs = await self._repo.list_audit_logs(user_id=user_id, resource_id=oid)
        audit_history = [
            TransactionAuditEntry(
                id=str(a["_id"]),
                action=str(a.get("action", "updated")),
                summary=str(a.get("summary", "Transaction updated")),
                changes=dict(a.get("changes", {})),
                created_at=a["created_at"],
            )
            for a in audit_docs
        ]

        return TransactionDetailResponse(
            transaction=self._to_public(doc, cat_map, acct_map),
            audit_history=audit_history,
            related_transaction=self._to_public(related_doc, cat_map, acct_map)
            if related_doc
            else None,
        )

    async def update_transaction(
        self,
        *,
        user_id: ObjectId,
        transaction_id: str,
        payload: TransactionUpdate,
    ) -> TransactionPublic:
        oid = _parse_oid(transaction_id, "transaction_id")
        existing = await self._repo.find_transaction_by_id(user_id=user_id, transaction_id=oid)
        if existing is None:
            raise AppException(
                code="TRANSACTION_NOT_FOUND",
                message="Transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if existing.get("status") == "reversed":
            raise AppException(
                code="REVERSED_TRANSACTION_IMMUTABLE",
                message="Reversed transactions cannot be modified",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        data = payload.model_dump(exclude_unset=True)
        if existing.get("type") == "transfer" and any(
            k in data for k in ("amount_minor", "account_id", "category_id")
        ):
            raise AppException(
                code="TRANSFER_FINANCIAL_FIELDS_LOCKED",
                message=(
                    "Transfer amount and accounts cannot be edited directly; "
                    "reverse the transfer instead"
                ),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        updates: dict[str, Any] = {}
        changes: dict[str, Any] = {}

        if "category_id" in data and data["category_id"] is not None:
            cat_oid = ObjectId(data["category_id"])
            cat_doc = await self._repo.find_category_for_user(user_id=user_id, category_id=cat_oid)
            if cat_doc is None:
                raise AppException(
                    code="CATEGORY_NOT_FOUND",
                    message="Selected category not found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            updates["category_id"] = cat_oid
            changes["category_id"] = {
                "from": str(existing.get("category_id")),
                "to": str(cat_oid),
            }

        if "account_id" in data and data["account_id"] is not None:
            acct_oid = ObjectId(data["account_id"])
            acct_doc = await self._repo.find_account_for_user(user_id=user_id, account_id=acct_oid)
            if acct_doc is None:
                raise AppException(
                    code="ACCOUNT_NOT_FOUND",
                    message="Selected account not found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            updates["account_id"] = acct_oid
            changes["account_id"] = {
                "from": str(existing.get("account_id")),
                "to": str(acct_oid),
            }

        if "occurred_at" in data and data["occurred_at"] is not None:
            occ = data["occurred_at"]
            if occ.tzinfo is None:
                occ = occ.replace(tzinfo=UTC)
            updates["occurred_at"] = occ.astimezone(UTC)
            changes["occurred_at"] = {
                "from": str(existing.get("occurred_at")),
                "to": str(updates["occurred_at"]),
            }

        for field in (
            "title",
            "amount_minor",
            "payment_method",
            "merchant",
            "description",
            "notes",
            "reference_number",
            "tags",
            "is_archived",
        ):
            if field in data:
                updates[field] = data[field]
                if existing.get(field) != data[field]:
                    changes[field] = {"from": existing.get(field), "to": data[field]}

        now_utc = datetime.now(UTC)
        updates["updated_at"] = now_utc
        updated = await self._repo.update_transaction(
            user_id=user_id, transaction_id=oid, updates=updates
        )
        if updated is None:
            raise AppException(
                code="TRANSACTION_NOT_FOUND",
                message="Transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if changes:
            await self._repo.record_audit_log(
                user_id=user_id,
                resource_id=oid,
                action="transaction_updated",
                summary=f"Updated {', '.join(changes.keys())}",
                changes=changes,
                now_utc=now_utc,
            )

        cat_map = await self._repo.lookup_categories_map(
            user_id=user_id,
            category_ids=[updated["category_id"]] if updated.get("category_id") else [],
        )
        acct_map = await self._repo.lookup_accounts_map(
            user_id=user_id,
            account_ids=[updated["account_id"]] if updated.get("account_id") else [],
        )
        return self._to_public(updated, cat_map, acct_map)

    async def reverse_transaction(
        self,
        *,
        user_id: ObjectId,
        transaction_id: str,
        payload: TransactionReverseRequest,
    ) -> TransactionPublic:
        oid = _parse_oid(transaction_id, "transaction_id")
        existing = await self._repo.find_transaction_by_id(user_id=user_id, transaction_id=oid)
        if existing is None:
            raise AppException(
                code="TRANSACTION_NOT_FOUND",
                message="Transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if existing.get("status") == "reversed":
            raise AppException(
                code="ALREADY_REVERSED",
                message="Transaction is already reversed",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if existing.get("type") == "transfer":
            raise AppException(
                code="USE_TRANSFER_REVERSAL",
                message="Use the transfer reversal action for account transfers",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        now_utc = datetime.now(UTC)
        updated = await self._repo.update_transaction(
            user_id=user_id,
            transaction_id=oid,
            updates={
                "status": "reversed",
                "reversal_reason": payload.reason,
                "reversed_at": now_utc,
                "updated_at": now_utc,
            },
        )
        if updated is None:
            raise AppException(
                code="TRANSACTION_NOT_FOUND",
                message="Transaction not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        await self._repo.record_audit_log(
            user_id=user_id,
            resource_id=oid,
            action="transaction_reversed",
            summary=f"Reversed transaction{f': {payload.reason}' if payload.reason else ''}",
            changes={"status": {"from": existing.get("status"), "to": "reversed"}},
            now_utc=now_utc,
        )

        cat_map = await self._repo.lookup_categories_map(
            user_id=user_id,
            category_ids=[updated["category_id"]] if updated.get("category_id") else [],
        )
        acct_map = await self._repo.lookup_accounts_map(
            user_id=user_id,
            account_ids=[updated["account_id"]] if updated.get("account_id") else [],
        )
        return self._to_public(updated, cat_map, acct_map)

    async def list_saved_filters(self, user_id: ObjectId) -> list[SavedFilterPublic]:
        docs = await self._repo.list_saved_filters(user_id)
        return [
            SavedFilterPublic(
                id=str(d["_id"]),
                name=str(d["name"]),
                is_default=bool(d.get("is_default", False)),
                filters=SavedFilterDefinition(**d["filters"]),
                created_at=d["created_at"],
                updated_at=d["updated_at"],
            )
            for d in docs
        ]

    async def create_saved_filter(
        self, *, user_id: ObjectId, payload: SavedFilterCreate
    ) -> SavedFilterPublic:
        norm = payload.name.strip().lower()
        existing = await self._repo.find_saved_filter_by_name(user_id=user_id, name_normalized=norm)
        if existing is not None:
            raise AppException(
                code="DUPLICATE_SAVED_FILTER",
                message="A saved filter with this name already exists",
                status_code=status.HTTP_409_CONFLICT,
            )
        now_utc = datetime.now(UTC)
        doc = await self._repo.create_saved_filter(
            {
                "user_id": user_id,
                "name": payload.name.strip(),
                "name_normalized": norm,
                "is_default": payload.is_default,
                "filters": payload.filters.model_dump(mode="json"),
                "created_at": now_utc,
                "updated_at": now_utc,
            }
        )
        return SavedFilterPublic(
            id=str(doc["_id"]),
            name=str(doc["name"]),
            is_default=bool(doc.get("is_default", False)),
            filters=SavedFilterDefinition(**doc["filters"]),
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    async def update_saved_filter(
        self, *, user_id: ObjectId, filter_id: str, payload: SavedFilterUpdate
    ) -> SavedFilterPublic:
        oid = _parse_oid(filter_id, "filter_id")
        data = payload.model_dump(exclude_unset=True)
        updates: dict[str, Any] = {"updated_at": datetime.now(UTC)}
        if "name" in data and data["name"] is not None:
            updates["name"] = data["name"].strip()
            updates["name_normalized"] = data["name"].strip().lower()
        if "is_default" in data and data["is_default"] is not None:
            updates["is_default"] = data["is_default"]
        if "filters" in data and data["filters"] is not None:
            updates["filters"] = payload.filters.model_dump(mode="json")  # type: ignore[union-attr]

        updated = await self._repo.update_saved_filter(
            user_id=user_id, filter_id=oid, updates=updates
        )
        if updated is None:
            raise AppException(
                code="SAVED_FILTER_NOT_FOUND",
                message="Saved filter not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return SavedFilterPublic(
            id=str(updated["_id"]),
            name=str(updated["name"]),
            is_default=bool(updated.get("is_default", False)),
            filters=SavedFilterDefinition(**updated["filters"]),
            created_at=updated["created_at"],
            updated_at=updated["updated_at"],
        )

    async def delete_saved_filter(self, *, user_id: ObjectId, filter_id: str) -> None:
        oid = _parse_oid(filter_id, "filter_id")
        deleted = await self._repo.delete_saved_filter(user_id=user_id, filter_id=oid)
        if not deleted:
            raise AppException(
                code="SAVED_FILTER_NOT_FOUND",
                message="Saved filter not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    async def bulk_actions(
        self, *, user_id: ObjectId, payload: BulkActionRequest
    ) -> BulkActionResponse:
        requested_oids = [ObjectId(tid) for tid in payload.transaction_ids]
        found_docs = await self._repo.find_transactions_by_ids(
            user_id=user_id, transaction_ids=requested_oids
        )
        doc_map = {str(d["_id"]): d for d in found_docs}

        target_cat_doc: dict[str, Any] | None = None
        if payload.action == "reassign_category":
            if not payload.category_id:
                raise AppException(
                    code="CATEGORY_REQUIRED",
                    message="category_id is required for reassign_category",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            target_cat_doc = await self._repo.find_category_for_user(
                user_id=user_id, category_id=ObjectId(payload.category_id)
            )
            if target_cat_doc is None:
                raise AppException(
                    code="CATEGORY_NOT_FOUND",
                    message="Target category not found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

        succeeded_ids: list[str] = []
        failed: list[BulkActionFailure] = []
        export_docs: list[dict[str, Any]] = []
        now_utc = datetime.now(UTC)

        for tid in payload.transaction_ids:
            doc = doc_map.get(tid)
            if doc is None:
                failed.append(BulkActionFailure(id=tid, reason="Not found or unauthorized"))
                continue

            if payload.action == "export":
                export_docs.append(doc)
                succeeded_ids.append(tid)
                continue

            if doc.get("status") == "reversed" and payload.action == "reassign_category":
                failed.append(
                    BulkActionFailure(id=tid, reason="Reversed transactions cannot be edited")
                )
                continue

            if payload.action == "reassign_category" and target_cat_doc is not None:
                if doc.get("type") == "transfer":
                    failed.append(
                        BulkActionFailure(
                            id=tid, reason="Transfers cannot be reassigned a category"
                        )
                    )
                    continue
                if target_cat_doc.get("type") != doc.get("type"):
                    failed.append(
                        BulkActionFailure(
                            id=tid,
                            reason=(
                                f"Category type '{target_cat_doc.get('type')}' "
                                f"mismatches '{doc.get('type')}'"
                            ),
                        )
                    )
                    continue
                await self._repo.update_transaction(
                    user_id=user_id,
                    transaction_id=doc["_id"],
                    updates={"category_id": target_cat_doc["_id"], "updated_at": now_utc},
                )
                await self._repo.record_audit_log(
                    user_id=user_id,
                    resource_id=doc["_id"],
                    action="bulk_category_reassigned",
                    summary=f"Reassigned category to '{target_cat_doc.get('name', '')}'",
                    changes={
                        "category_id": {
                            "from": str(doc.get("category_id")),
                            "to": str(target_cat_doc["_id"]),
                        }
                    },
                    now_utc=now_utc,
                )
                succeeded_ids.append(tid)

            elif payload.action == "add_tags":
                existing_tags = list(doc.get("tags", []))
                seen_lower = {t.lower() for t in existing_tags}
                merged = list(existing_tags)
                for raw_tag in payload.tags:
                    t = raw_tag.strip()[:30]
                    if t and t.lower() not in seen_lower:
                        seen_lower.add(t.lower())
                        merged.append(t)
                await self._repo.update_transaction(
                    user_id=user_id,
                    transaction_id=doc["_id"],
                    updates={"tags": merged[:20], "updated_at": now_utc},
                )
                await self._repo.record_audit_log(
                    user_id=user_id,
                    resource_id=doc["_id"],
                    action="bulk_tags_added",
                    summary="Updated tags via bulk action",
                    changes={"tags": {"from": existing_tags, "to": merged[:20]}},
                    now_utc=now_utc,
                )
                succeeded_ids.append(tid)

            elif payload.action in {"archive", "unarchive"}:
                archived_val = payload.action == "archive"
                await self._repo.update_transaction(
                    user_id=user_id,
                    transaction_id=doc["_id"],
                    updates={"is_archived": archived_val, "updated_at": now_utc},
                )
                await self._repo.record_audit_log(
                    user_id=user_id,
                    resource_id=doc["_id"],
                    action=f"bulk_{payload.action}",
                    summary=f"Transaction {'archived' if archived_val else 'unarchived'}",
                    changes={
                        "is_archived": {
                            "from": doc.get("is_archived", False),
                            "to": archived_val,
                        }
                    },
                    now_utc=now_utc,
                )
                succeeded_ids.append(tid)

        csv_content: str | None = None
        if payload.action == "export":
            csv_content = await self._render_csv(user_id=user_id, docs=export_docs)

        return BulkActionResponse(
            action=payload.action,
            total_requested=len(payload.transaction_ids),
            succeeded_ids=succeeded_ids,
            failed=failed,
            csv_content=csv_content,
        )

    async def export_filtered_csv(
        self,
        *,
        user_id: ObjectId,
        date_preset: TransactionDatePreset = "all",
        start_date: date | None = None,
        end_date: date | None = None,
        kind: str = "all",
        category_id: str | None = None,
        account_id: str | None = None,
        currency: str | None = None,
        q: str | None = None,
    ) -> str:
        query, _ = await self._build_query_from_params(
            user_id=user_id,
            date_preset=date_preset,
            start_date=start_date,
            end_date=end_date,
            kind=kind,
            category_id=category_id,
            account_id=account_id,
            currency=currency,
            q=q,
        )
        docs, _ = await self._repo.list_transactions(
            query=query, sort_key="newest", page=1, page_size=2000
        )
        return await self._render_csv(user_id=user_id, docs=docs)

    async def _render_csv(self, *, user_id: ObjectId, docs: list[dict[str, Any]]) -> str:
        cat_ids = list({d["category_id"] for d in docs if d.get("category_id")})
        acct_ids = list({d["account_id"] for d in docs if d.get("account_id")})
        cat_map = await self._repo.lookup_categories_map(user_id=user_id, category_ids=cat_ids)
        acct_map = await self._repo.lookup_accounts_map(user_id=user_id, account_ids=acct_ids)

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "ID",
                "Title",
                "Type",
                "Status",
                "AmountMinor",
                "Currency",
                "Category",
                "Account",
                "PaymentMethod",
                "Merchant",
                "OccurredAt",
                "ReferenceNumber",
                "Tags",
            ]
        )
        for doc in docs:
            pub = self._to_public(doc, cat_map, acct_map)
            writer.writerow(
                [
                    _csv_safe(pub.id),
                    _csv_safe(pub.title),
                    _csv_safe(pub.display_kind),
                    _csv_safe(pub.status),
                    pub.amount_minor,
                    _csv_safe(pub.currency),
                    _csv_safe(pub.category_name),
                    _csv_safe(pub.account_name),
                    _csv_safe(pub.payment_method or ""),
                    _csv_safe(pub.merchant or ""),
                    _csv_safe(pub.occurred_at.isoformat()),
                    _csv_safe(pub.reference_number or ""),
                    _csv_safe(";".join(pub.tags)),
                ]
            )
        return buf.getvalue()
