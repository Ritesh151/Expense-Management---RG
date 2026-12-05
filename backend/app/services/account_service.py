from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from math import ceil
from typing import Any
from zoneinfo import ZoneInfo

from bson import ObjectId
from fastapi import status

from app.core.currency import get_currency_exponent
from app.core.exceptions import AppException
from app.repositories.account_repository import AccountRepository
from app.schemas.accounts import (
    AccountCreate,
    AccountPublic,
    AccountSummaryResponse,
    AccountTransactionItem,
    AccountTransactionsResponse,
    AccountUpdate,
    TransferCreate,
    TransferPublic,
    _mask_account_number,
)


def _parse_oid(raw_id: str, label: str = "ID") -> ObjectId:
    if not ObjectId.is_valid(raw_id):
        raise AppException(
            code="INVALID_ID",
            message=f"Invalid {label} format",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return ObjectId(raw_id)


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


class AccountService:
    """Account management, balance engine, credit card liabilities, and atomic transfers."""

    def __init__(self, repo: AccountRepository) -> None:
        self._repo = repo

    def _compute_account_public(
        self, doc: dict[str, Any], credits: int, debits: int
    ) -> AccountPublic:
        acct_type = str(doc.get("account_type", "bank"))
        is_liability = acct_type == "credit_card"
        currency = str(doc.get("currency", "USD")).upper()
        opening = int(doc.get("opening_balance_minor", 0))

        if is_liability:
            outstanding = opening + debits - credits
            limit = doc.get("credit_limit_minor")
            limit_int = int(limit) if limit is not None else 0
            available_credit = limit_int - outstanding
            current_balance = -outstanding
        else:
            current_balance = opening + credits - debits
            outstanding = 0
            limit_int = None
            available_credit = None

        return AccountPublic(
            id=str(doc["_id"]),
            name=str(doc["name"]),
            account_type=acct_type,
            is_liability=is_liability,
            institution_name=doc.get("institution_name"),
            masked_identifier=doc.get("masked_identifier"),
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            opening_balance_minor=opening,
            current_balance_minor=current_balance,
            outstanding_liability_minor=outstanding,
            credit_limit_minor=limit_int if is_liability else None,
            available_credit_minor=available_credit,
            billing_cycle_day=doc.get("billing_cycle_day"),
            due_day=doc.get("due_day"),
            description=doc.get("description"),
            icon=str(doc.get("icon", "landmark")),
            color=str(doc.get("color", "#577A62")),
            is_default=bool(doc.get("is_default", False)),
            is_archived=bool(doc.get("is_archived", False)),
            include_in_net_worth=bool(doc.get("include_in_net_worth", True)),
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    async def list_accounts(
        self, *, user_id: ObjectId, include_archived: bool = False
    ) -> list[AccountPublic]:
        docs = await self._repo.list_accounts(user_id=user_id, include_archived=include_archived)
        flows = await self._repo.aggregate_account_flows(user_id)
        return [self._compute_account_public(d, *flows.get(d["_id"], (0, 0))) for d in docs]

    async def get_account(self, *, user_id: ObjectId, account_id: str) -> AccountPublic:
        oid = _parse_oid(account_id, "account_id")
        doc = await self._repo.find_account_by_id(user_id=user_id, account_id=oid)
        if doc is None:
            raise AppException(
                code="ACCOUNT_NOT_FOUND",
                message="Account not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        flows = await self._repo.aggregate_account_flows(user_id)
        return self._compute_account_public(doc, *flows.get(doc["_id"], (0, 0)))

    async def create_account(self, *, user_id: ObjectId, payload: AccountCreate) -> AccountPublic:
        if await self._repo.find_account_by_name(user_id=user_id, name=payload.name):
            raise AppException(
                code="DUPLICATE_ACCOUNT",
                message="An account with this name already exists",
                status_code=status.HTTP_409_CONFLICT,
            )

        if payload.is_default:
            await self._repo.clear_default_account(user_id)

        now = datetime.now(UTC)
        doc: dict[str, Any] = {
            "user_id": user_id,
            "name": payload.name.strip(),
            "name_normalized": payload.name.strip().lower(),
            "account_type": payload.account_type,
            "institution_name": payload.institution_name,
            "masked_identifier": _mask_account_number(payload.account_number_or_nickname),
            "currency": payload.currency,
            "opening_balance_minor": payload.opening_balance_minor,
            "credit_limit_minor": payload.credit_limit_minor,
            "billing_cycle_day": payload.billing_cycle_day,
            "due_day": payload.due_day,
            "description": payload.description,
            "icon": payload.icon,
            "color": payload.color,
            "is_default": payload.is_default,
            "is_archived": False,
            "include_in_net_worth": payload.include_in_net_worth,
            "is_deleted": False,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        }
        created = await self._repo.create_account(doc)
        return self._compute_account_public(created, 0, 0)

    async def update_account(
        self, *, user_id: ObjectId, account_id: str, payload: AccountUpdate
    ) -> AccountPublic:
        oid = _parse_oid(account_id, "account_id")
        existing = await self._repo.find_account_by_id(user_id=user_id, account_id=oid)
        if existing is None:
            raise AppException(
                code="ACCOUNT_NOT_FOUND",
                message="Account not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        updates: dict[str, Any] = {}
        if payload.name is not None:
            dup = await self._repo.find_account_by_name(user_id=user_id, name=payload.name)
            if dup is not None and dup["_id"] != oid:
                raise AppException(
                    code="DUPLICATE_ACCOUNT",
                    message="An account with this name already exists",
                    status_code=status.HTTP_409_CONFLICT,
                )
            updates["name"] = payload.name.strip()
            updates["name_normalized"] = payload.name.strip().lower()
        if payload.institution_name is not None:
            updates["institution_name"] = payload.institution_name
        if payload.account_number_or_nickname is not None:
            updates["masked_identifier"] = _mask_account_number(payload.account_number_or_nickname)
        if payload.credit_limit_minor is not None:
            updates["credit_limit_minor"] = payload.credit_limit_minor
        if payload.billing_cycle_day is not None:
            updates["billing_cycle_day"] = payload.billing_cycle_day
        if payload.due_day is not None:
            updates["due_day"] = payload.due_day
        if payload.description is not None:
            updates["description"] = payload.description
        if payload.icon is not None:
            updates["icon"] = payload.icon
        if payload.color is not None:
            updates["color"] = payload.color
        if payload.is_default is not None:
            if payload.is_default:
                await self._repo.clear_default_account(user_id)
            updates["is_default"] = payload.is_default
        if payload.is_archived is not None:
            updates["is_archived"] = payload.is_archived
        if payload.include_in_net_worth is not None:
            updates["include_in_net_worth"] = payload.include_in_net_worth

        updated = await self._repo.update_account(user_id=user_id, account_id=oid, updates=updates)
        assert updated is not None
        flows = await self._repo.aggregate_account_flows(user_id)
        return self._compute_account_public(updated, *flows.get(oid, (0, 0)))

    async def delete_or_archive_account(self, *, user_id: ObjectId, account_id: str) -> str:
        oid = _parse_oid(account_id, "account_id")
        existing = await self._repo.find_account_by_id(user_id=user_id, account_id=oid)
        if existing is None:
            raise AppException(
                code="ACCOUNT_NOT_FOUND",
                message="Account not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if await self._repo.account_has_transactions(user_id=user_id, account_id=oid):
            await self._repo.update_account(
                user_id=user_id,
                account_id=oid,
                updates={"is_archived": True, "is_default": False},
            )
            return (
                "Account has historical transactions and was archived to preserve financial history"
            )

        await self._repo.soft_delete_account(user_id=user_id, account_id=oid)
        return "Account deleted"

    def _to_transfer_public(
        self, doc: dict[str, Any], acct_names: dict[ObjectId, str]
    ) -> TransferPublic:
        src_oid = doc["source_account_id"]
        dst_oid = doc["destination_account_id"]
        src_curr = str(doc["source_currency"]).upper()
        dst_curr = str(doc["destination_currency"]).upper()
        return TransferPublic(
            id=str(doc["_id"]),
            source_account_id=str(src_oid),
            source_account_name=acct_names.get(src_oid, "Source Account"),
            destination_account_id=str(dst_oid),
            destination_account_name=acct_names.get(dst_oid, "Destination Account"),
            source_amount_minor=int(doc["source_amount_minor"]),
            source_currency=src_curr,
            source_exponent=get_currency_exponent(src_curr),
            destination_amount_minor=int(doc["destination_amount_minor"]),
            destination_currency=dst_curr,
            destination_exponent=get_currency_exponent(dst_curr),
            exchange_rate=str(doc["exchange_rate"]),
            occurred_at=doc["occurred_at"],
            description=doc.get("description"),
            reference_number=doc.get("reference_number"),
            status=doc.get("status", "posted"),
            created_at=doc["created_at"],
        )

    async def create_transfer(
        self, *, user_id: ObjectId, payload: TransferCreate
    ) -> TransferPublic:
        src_oid = _parse_oid(payload.source_account_id, "source_account_id")
        dst_oid = _parse_oid(payload.destination_account_id, "destination_account_id")

        if payload.idempotency_key:
            existing = await self._repo.find_transfer_by_idempotency_key(
                user_id=user_id, idempotency_key=payload.idempotency_key
            )
            if existing is not None:
                accts = await self._repo.list_accounts(user_id=user_id, include_archived=True)
                return self._to_transfer_public(existing, {a["_id"]: str(a["name"]) for a in accts})

        src_doc = await self._repo.find_account_by_id(user_id=user_id, account_id=src_oid)
        dst_doc = await self._repo.find_account_by_id(user_id=user_id, account_id=dst_oid)
        if src_doc is None or bool(src_doc.get("is_archived", False)):
            raise AppException(
                code="INVALID_SOURCE_ACCOUNT",
                message="Active source account not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if dst_doc is None or bool(dst_doc.get("is_archived", False)):
            raise AppException(
                code="INVALID_DESTINATION_ACCOUNT",
                message="Active destination account not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        flows = await self._repo.aggregate_account_flows(user_id)
        src_pub = self._compute_account_public(src_doc, *flows.get(src_oid, (0, 0)))

        if src_pub.is_liability:
            avail = src_pub.available_credit_minor or 0
            if payload.amount_minor > avail:
                raise AppException(
                    code="INSUFFICIENT_CREDIT",
                    message="Transfer amount exceeds available credit limit",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
        else:
            if payload.amount_minor > src_pub.current_balance_minor:
                raise AppException(
                    code="INSUFFICIENT_BALANCE",
                    message="Transfer amount exceeds available account balance",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        src_curr = src_pub.currency
        dst_curr = str(dst_doc.get("currency", "USD")).upper()
        src_exp = get_currency_exponent(src_curr)
        dst_exp = get_currency_exponent(dst_curr)

        if src_curr == dst_curr:
            rate = Decimal("1")
            dst_amount_minor = payload.amount_minor
        else:
            if payload.exchange_rate is None:
                raise AppException(
                    code="EXCHANGE_RATE_REQUIRED",
                    message=(
                        f"exchange_rate is required for cross-currency transfer "
                        f"({src_curr} -> {dst_curr})"
                    ),
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            rate = payload.exchange_rate
            src_major = Decimal(payload.amount_minor) / (Decimal(10) ** src_exp)
            dst_major = src_major * rate
            dst_amount_minor = int(
                (dst_major * (Decimal(10) ** dst_exp)).quantize(
                    Decimal("1"), rounding=ROUND_HALF_EVEN
                )
            )
            if dst_amount_minor <= 0:
                raise AppException(
                    code="INVALID_CONVERSION",
                    message="Converted destination amount must be greater than zero",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        now = datetime.now(UTC)
        occ_utc = _ensure_utc(payload.occurred_at)
        transfer_doc: dict[str, Any] = {
            "user_id": user_id,
            "source_account_id": src_oid,
            "destination_account_id": dst_oid,
            "source_amount_minor": payload.amount_minor,
            "source_currency": src_curr,
            "destination_amount_minor": dst_amount_minor,
            "destination_currency": dst_curr,
            "exchange_rate": str(rate),
            "occurred_at": occ_utc,
            "description": payload.description,
            "reference_number": payload.reference_number,
            "idempotency_key": payload.idempotency_key,
            "status": "posted",
            "created_at": now,
            "updated_at": now,
        }
        debit_leg: dict[str, Any] = {
            "user_id": user_id,
            "type": "transfer",
            "transfer_direction": "out",
            "counterparty_account_id": dst_oid,
            "account_id": src_oid,
            "category_id": None,
            "amount_minor": payload.amount_minor,
            "currency": src_curr,
            "title": payload.description or f"Transfer to {dst_doc['name']}",
            "reference_number": payload.reference_number,
            "status": "posted",
            "is_refund": False,
            "is_deleted": False,
            "deleted_at": None,
            "occurred_at": occ_utc,
            "created_at": now,
            "updated_at": now,
        }
        credit_leg: dict[str, Any] = {
            "user_id": user_id,
            "type": "transfer",
            "transfer_direction": "in",
            "counterparty_account_id": src_oid,
            "account_id": dst_oid,
            "category_id": None,
            "amount_minor": dst_amount_minor,
            "currency": dst_curr,
            "title": payload.description or f"Transfer from {src_doc['name']}",
            "reference_number": payload.reference_number,
            "status": "posted",
            "is_refund": False,
            "is_deleted": False,
            "deleted_at": None,
            "occurred_at": occ_utc,
            "created_at": now,
            "updated_at": now,
        }

        created = await self._repo.create_transfer_and_legs(
            transfer_doc=transfer_doc, debit_leg=debit_leg, credit_leg=credit_leg
        )
        return self._to_transfer_public(
            created, {src_oid: str(src_doc["name"]), dst_oid: str(dst_doc["name"])}
        )

    async def list_transfers(self, user_id: ObjectId) -> list[TransferPublic]:
        docs = await self._repo.list_transfers(user_id)
        accts = await self._repo.list_accounts(user_id=user_id, include_archived=True)
        names = {a["_id"]: str(a["name"]) for a in accts}
        return [self._to_transfer_public(d, names) for d in docs]

    async def get_transfer(self, *, user_id: ObjectId, transfer_id: str) -> TransferPublic:
        oid = _parse_oid(transfer_id, "transfer_id")
        doc = await self._repo.find_transfer_by_id(user_id=user_id, transfer_id=oid)
        if doc is None:
            raise AppException(
                code="TRANSFER_NOT_FOUND",
                message="Transfer not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        accts = await self._repo.list_accounts(user_id=user_id, include_archived=True)
        return self._to_transfer_public(doc, {a["_id"]: str(a["name"]) for a in accts})

    async def reverse_transfer(self, *, user_id: ObjectId, transfer_id: str) -> TransferPublic:
        oid = _parse_oid(transfer_id, "transfer_id")
        updated = await self._repo.reverse_transfer_and_legs(user_id=user_id, transfer_id=oid)
        if updated is None:
            raise AppException(
                code="TRANSFER_NOT_FOUND",
                message="Posted transfer not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        accts = await self._repo.list_accounts(user_id=user_id, include_archived=True)
        return self._to_transfer_public(updated, {a["_id"]: str(a["name"]) for a in accts})

    async def get_summary(self, user_id: ObjectId) -> AccountSummaryResponse:
        prefs = await self._repo.get_user_preferences(user_id)
        currency = prefs["default_currency"]
        accounts = await self.list_accounts(user_id=user_id, include_archived=False)
        transfers = await self.list_transfers(user_id)

        total_assets = 0
        total_liabilities = 0
        for acct in accounts:
            if not acct.include_in_net_worth or acct.currency != currency:
                continue
            if acct.is_liability:
                total_liabilities += acct.outstanding_liability_minor
            else:
                total_assets += acct.current_balance_minor

        return AccountSummaryResponse(
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            total_assets_minor=total_assets,
            total_liabilities_minor=total_liabilities,
            net_worth_minor=total_assets - total_liabilities,
            active_accounts_count=len(accounts),
            accounts=accounts,
            recent_transfers=transfers[:10],
        )

    async def list_account_transactions(
        self,
        *,
        user_id: ObjectId,
        account_id: str,
        q: str | None = None,
        tx_type: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> AccountTransactionsResponse:
        oid = _parse_oid(account_id, "account_id")
        if await self._repo.find_account_by_id(user_id=user_id, account_id=oid) is None:
            raise AppException(
                code="ACCOUNT_NOT_FOUND",
                message="Account not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        prefs = await self._repo.get_user_preferences(user_id)
        tz = ZoneInfo(prefs["timezone"])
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

        docs, total, cat_names = await self._repo.list_account_transactions(
            user_id=user_id,
            account_id=oid,
            q=q,
            tx_type=tx_type,
            start_utc=start_utc,
            end_utc=end_utc,
            sort_order=-1 if sort_order == "desc" else 1,
            page=page,
            page_size=page_size,
        )

        items = [
            AccountTransactionItem(
                id=str(d["_id"]),
                title=str(d.get("title", "Transaction")),
                type=d["type"],
                transfer_direction=d.get("transfer_direction"),
                amount_minor=int(d["amount_minor"]),
                currency=str(d.get("currency", "USD")).upper(),
                minor_unit_exponent=get_currency_exponent(str(d.get("currency", "USD"))),
                category_name=(
                    cat_names.get(d["category_id"], "Uncategorized")
                    if d.get("category_id")
                    else ("Transfer" if d["type"] == "transfer" else "Uncategorized")
                ),
                occurred_at=d["occurred_at"],
                status=d.get("status", "posted"),
                reference_number=d.get("reference_number"),
            )
            for d in docs
        ]
        total_pages = max(1, ceil(total / page_size)) if total > 0 else 1
        return AccountTransactionsResponse(
            items=items,
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=total_pages,
        )
