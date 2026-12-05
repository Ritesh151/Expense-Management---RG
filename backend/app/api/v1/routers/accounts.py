from datetime import date
from typing import Annotated, Literal

from app.api.dependencies import AuthenticatedContext, get_account_service, get_current_auth
from app.schemas.accounts import AccountCreate, AccountUpdate, TransferCreate
from app.services.account_service import AccountService
from fastapi import APIRouter, Depends, Query, Request, status

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get("/summary")
async def get_accounts_summary(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    summary = await service.get_summary(auth.user_id)
    return {
        "success": True,
        "data": summary.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/transfers", status_code=status.HTTP_201_CREATED)
async def create_transfer(
    payload: TransferCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    transfer = await service.create_transfer(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"transfer": transfer.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/transfers")
async def list_transfers(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    transfers = await service.list_transfers(auth.user_id)
    return {
        "success": True,
        "data": {"transfers": [t.model_dump(mode="json") for t in transfers]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/transfers/{transfer_id}")
async def get_transfer(
    transfer_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    transfer = await service.get_transfer(user_id=auth.user_id, transfer_id=transfer_id)
    return {
        "success": True,
        "data": {"transfer": transfer.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/transfers/{transfer_id}/reverse")
async def reverse_transfer(
    transfer_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    transfer = await service.reverse_transfer(user_id=auth.user_id, transfer_id=transfer_id)
    return {
        "success": True,
        "data": {"transfer": transfer.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_account(
    payload: AccountCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    account = await service.create_account(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"account": account.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("")
async def list_accounts(
    request: Request,
    include_archived: bool = Query(default=False),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    accounts = await service.list_accounts(user_id=auth.user_id, include_archived=include_archived)
    return {
        "success": True,
        "data": {"accounts": [a.model_dump(mode="json") for a in accounts]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{account_id}")
async def get_account(
    account_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    account = await service.get_account(user_id=auth.user_id, account_id=account_id)
    return {
        "success": True,
        "data": {"account": account.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/{account_id}")
async def update_account(
    account_id: str,
    payload: AccountUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    account = await service.update_account(
        user_id=auth.user_id, account_id=account_id, payload=payload
    )
    return {
        "success": True,
        "data": {"account": account.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/{account_id}")
async def delete_account(
    account_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    message = await service.delete_or_archive_account(user_id=auth.user_id, account_id=account_id)
    return {
        "success": True,
        "data": {"message": message},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{account_id}/transactions")
async def list_account_transactions(
    account_id: str,
    request: Request,
    q: str | None = Query(default=None, max_length=100),
    type: Literal["income", "expense", "transfer"] | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AccountService = Depends(get_account_service),
) -> dict[str, object]:
    data = await service.list_account_transactions(
        user_id=auth.user_id,
        account_id=account_id,
        q=q,
        tx_type=type,
        start_date=start_date,
        end_date=end_date,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
