from datetime import UTC, datetime
from math import ceil
from typing import Any, Literal

from bson import ObjectId
from fastapi import status

from app.core.currency import get_currency_exponent
from app.core.exceptions import AppException
from app.repositories.category_repository import CategoryRepository
from app.schemas.accounts import (
    AccountTransactionItem,
    AccountTransactionsResponse,
    CategoryCreate,
    CategoryPublic,
    CategoryUpdate,
)


def _parse_oid(raw_id: str, label: str = "ID") -> ObjectId:
    if not ObjectId.is_valid(raw_id):
        raise AppException(
            code="INVALID_ID",
            message=f"Invalid {label} format",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return ObjectId(raw_id)


class CategoryService:
    """Unified income and expense category management with safe archival and reassignment."""

    def __init__(self, repo: CategoryRepository) -> None:
        self._repo = repo

    def _to_public(self, doc: dict[str, Any], tx_count: int) -> CategoryPublic:
        return CategoryPublic(
            id=str(doc["_id"]),
            name=str(doc["name"]),
            type=doc["type"],
            description=doc.get("description"),
            icon=str(doc.get("icon", "tag")),
            color=str(doc.get("color", "#577A62")),
            is_active=bool(doc.get("is_active", True)),
            is_system=bool(doc.get("is_system", False)),
            transaction_count=tx_count,
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    async def list_categories(
        self,
        *,
        user_id: ObjectId,
        cat_type: Literal["income", "expense"] | None = None,
        include_archived: bool = True,
    ) -> list[CategoryPublic]:
        await self._repo.ensure_defaults(user_id)
        docs = await self._repo.list_categories(
            user_id=user_id, cat_type=cat_type, include_archived=include_archived
        )
        counts = await self._repo.count_transactions_by_category(user_id)
        return [self._to_public(d, counts.get(d["_id"], 0)) for d in docs]

    async def get_category(self, *, user_id: ObjectId, category_id: str) -> CategoryPublic:
        oid = _parse_oid(category_id, "category_id")
        doc = await self._repo.find_category_by_id(user_id=user_id, category_id=oid)
        if doc is None:
            raise AppException(
                code="CATEGORY_NOT_FOUND",
                message="Category not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        counts = await self._repo.count_transactions_by_category(user_id)
        return self._to_public(doc, counts.get(oid, 0))

    async def create_category(
        self, *, user_id: ObjectId, payload: CategoryCreate
    ) -> CategoryPublic:
        await self._repo.ensure_defaults(user_id)
        if await self._repo.find_category_by_name(
            user_id=user_id, cat_type=payload.type, name=payload.name
        ):
            raise AppException(
                code="DUPLICATE_CATEGORY",
                message=f"A {payload.type} category with this name already exists",
                status_code=status.HTTP_409_CONFLICT,
            )
        now = datetime.now(UTC)
        doc: dict[str, Any] = {
            "user_id": user_id,
            "name": payload.name.strip(),
            "name_normalized": payload.name.strip().lower(),
            "type": payload.type,
            "description": payload.description,
            "icon": payload.icon,
            "color": payload.color,
            "is_active": payload.is_active,
            "is_system": False,
            "is_deleted": False,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        }
        created = await self._repo.create_category(doc)
        return self._to_public(created, 0)

    async def update_category(
        self, *, user_id: ObjectId, category_id: str, payload: CategoryUpdate
    ) -> CategoryPublic:
        oid = _parse_oid(category_id, "category_id")
        existing = await self._repo.find_category_by_id(user_id=user_id, category_id=oid)
        if existing is None:
            raise AppException(
                code="CATEGORY_NOT_FOUND",
                message="Category not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        updates: dict[str, Any] = {}
        if payload.name is not None:
            dup = await self._repo.find_category_by_name(
                user_id=user_id, cat_type=str(existing["type"]), name=payload.name
            )
            if dup is not None and dup["_id"] != oid:
                raise AppException(
                    code="DUPLICATE_CATEGORY",
                    message=f"A {existing['type']} category with this name already exists",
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

        updated = await self._repo.update_category(
            user_id=user_id, category_id=oid, updates=updates
        )
        assert updated is not None
        counts = await self._repo.count_transactions_by_category(user_id)
        return self._to_public(updated, counts.get(oid, 0))

    async def delete_or_reassign_category(
        self,
        *,
        user_id: ObjectId,
        category_id: str,
        reassign_to_category_id: str | None = None,
    ) -> str:
        oid = _parse_oid(category_id, "category_id")
        doc = await self._repo.find_category_by_id(user_id=user_id, category_id=oid)
        if doc is None:
            raise AppException(
                code="CATEGORY_NOT_FOUND",
                message="Category not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        counts = await self._repo.count_transactions_by_category(user_id)
        tx_count = counts.get(oid, 0)

        if reassign_to_category_id is not None:
            target_oid = _parse_oid(reassign_to_category_id, "reassign_to_category_id")
            if target_oid == oid:
                raise AppException(
                    code="INVALID_REASSIGNMENT",
                    message="Target category must be different",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            target = await self._repo.find_category_by_id(user_id=user_id, category_id=target_oid)
            if target is None or target["type"] != doc["type"] or not target.get("is_active", True):
                raise AppException(
                    code="INVALID_REASSIGNMENT",
                    message="Target category must be an active category of the same type",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            await self._repo.reassign_category_transactions(
                user_id=user_id, from_category_id=oid, to_category_id=target_oid
            )
            await self._repo.soft_delete_category(user_id=user_id, category_id=oid)
            return f"Reassigned {tx_count} transaction(s) and deleted category"

        if tx_count > 0:
            await self._repo.update_category(
                user_id=user_id, category_id=oid, updates={"is_active": False}
            )
            return "Category has historical transactions and was archived to preserve history"

        await self._repo.soft_delete_category(user_id=user_id, category_id=oid)
        return "Category deleted"

    async def list_category_transactions(
        self,
        *,
        user_id: ObjectId,
        category_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> AccountTransactionsResponse:
        oid = _parse_oid(category_id, "category_id")
        doc = await self._repo.find_category_by_id(user_id=user_id, category_id=oid)
        if doc is None:
            raise AppException(
                code="CATEGORY_NOT_FOUND",
                message="Category not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        docs, total = await self._repo.list_category_transactions(
            user_id=user_id, category_id=oid, page=page, page_size=page_size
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
                category_name=str(doc["name"]),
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
