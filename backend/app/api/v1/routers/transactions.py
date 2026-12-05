from datetime import date
from typing import Annotated, Literal

from app.api.dependencies import AuthenticatedContext, get_current_auth, get_transaction_service
from app.schemas.transactions import (
    BulkActionRequest,
    SavedFilterCreate,
    SavedFilterUpdate,
    TransactionDatePreset,
    TransactionKind,
    TransactionReverseRequest,
    TransactionSort,
    TransactionUpdate,
)
from app.services.transaction_service import TransactionService
from fastapi import APIRouter, Depends, Query, Request, status

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("")
async def list_transactions(
    request: Request,
    date_preset: TransactionDatePreset = Query(default="all"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    kind: TransactionKind = Query(default="all"),
    category_id: str | None = Query(default=None),
    account_id: str | None = Query(default=None),
    payment_method: str | None = Query(default=None, max_length=40),
    tx_status: Literal["posted", "pending", "reversed"] | None = Query(
        default=None, alias="status"
    ),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    merchant: str | None = Query(default=None, max_length=80),
    tag: str | None = Query(default=None, max_length=30),
    min_amount_minor: int | None = Query(default=None, ge=0),
    max_amount_minor: int | None = Query(default=None, ge=0),
    exact_amount_minor: int | None = Query(default=None, ge=0),
    include_archived: bool = Query(default=False),
    q: str | None = Query(default=None, max_length=100),
    sort: TransactionSort = Query(default="newest"),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    data = await service.list_transactions(
        user_id=auth.user_id,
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
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/search")
async def search_transactions(
    request: Request,
    q: str = Query(..., min_length=1, max_length=100),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    sort: TransactionSort = Query(default="newest"),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    data = await service.list_transactions(
        user_id=auth.user_id,
        q=q,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/summary")
async def get_transaction_summary(
    request: Request,
    date_preset: TransactionDatePreset = Query(default="all"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    kind: TransactionKind = Query(default="all"),
    category_id: str | None = Query(default=None),
    account_id: str | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    q: str | None = Query(default=None, max_length=100),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    summary = await service.get_summary(
        user_id=auth.user_id,
        date_preset=date_preset,
        start_date=start_date,
        end_date=end_date,
        kind=kind,
        category_id=category_id,
        account_id=account_id,
        currency=currency,
        q=q,
    )
    return {
        "success": True,
        "data": {"summary": summary.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/saved-filters")
async def list_saved_filters(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    filters = await service.list_saved_filters(auth.user_id)
    return {
        "success": True,
        "data": {"saved_filters": [f.model_dump(mode="json") for f in filters]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/saved-filters", status_code=status.HTTP_201_CREATED)
async def create_saved_filter(
    payload: SavedFilterCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    saved = await service.create_saved_filter(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"saved_filter": saved.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/saved-filters/{filter_id}")
async def update_saved_filter(
    filter_id: str,
    payload: SavedFilterUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    saved = await service.update_saved_filter(
        user_id=auth.user_id, filter_id=filter_id, payload=payload
    )
    return {
        "success": True,
        "data": {"saved_filter": saved.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/saved-filters/{filter_id}")
async def delete_saved_filter(
    filter_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    await service.delete_saved_filter(user_id=auth.user_id, filter_id=filter_id)
    return {
        "success": True,
        "data": {"message": "Saved filter deleted"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/bulk-actions")
async def bulk_actions(
    payload: BulkActionRequest,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    result = await service.bulk_actions(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": result.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/export")
async def export_transactions(
    request: Request,
    date_preset: TransactionDatePreset = Query(default="all"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    kind: TransactionKind = Query(default="all"),
    category_id: str | None = Query(default=None),
    account_id: str | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    q: str | None = Query(default=None, max_length=100),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    csv_content = await service.export_filtered_csv(
        user_id=auth.user_id,
        date_preset=date_preset,
        start_date=start_date,
        end_date=end_date,
        kind=kind,
        category_id=category_id,
        account_id=account_id,
        currency=currency,
        q=q,
    )
    return {
        "success": True,
        "data": {"csv_content": csv_content, "filename": "transactions-export.csv"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{transaction_id}")
async def get_transaction_detail(
    transaction_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    detail = await service.get_transaction_detail(
        user_id=auth.user_id, transaction_id=transaction_id
    )
    return {
        "success": True,
        "data": detail.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/{transaction_id}")
async def update_transaction(
    transaction_id: str,
    payload: TransactionUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    tx = await service.update_transaction(
        user_id=auth.user_id, transaction_id=transaction_id, payload=payload
    )
    return {
        "success": True,
        "data": {"transaction": tx.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/{transaction_id}/reverse")
async def reverse_transaction(
    transaction_id: str,
    payload: TransactionReverseRequest,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: TransactionService = Depends(get_transaction_service),
) -> dict[str, object]:
    tx = await service.reverse_transaction(
        user_id=auth.user_id, transaction_id=transaction_id, payload=payload
    )
    return {
        "success": True,
        "data": {"transaction": tx.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
