from datetime import date
from typing import Annotated, Literal

from app.api.dependencies import AuthenticatedContext, get_current_auth, get_income_service
from app.schemas.income import (
    IncomeCategoryCreate,
    IncomeCategoryUpdate,
    IncomeCreate,
    IncomeUpdate,
    RecurringIncomeCreate,
    RecurringIncomeUpdate,
)
from app.services.income_service import IncomeService
from fastapi import APIRouter, Depends, Query, Request, status

router = APIRouter(prefix="/income", tags=["Income"])


@router.get("/accounts")
async def list_income_accounts(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    accounts = await service.list_accounts(auth.user_id)
    return {
        "success": True,
        "data": {"accounts": [a.model_dump(mode="json") for a in accounts]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/summary")
async def get_income_summary(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    summary = await service.get_summary(user_id=auth.user_id)
    return {
        "success": True,
        "data": summary.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics")
async def get_income_analytics(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    analytics = await service.get_analytics(user_id=auth.user_id)
    return {
        "success": True,
        "data": analytics.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/categories")
async def list_income_categories(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    categories = await service.list_categories(auth.user_id)
    return {
        "success": True,
        "data": {"categories": [c.model_dump(mode="json") for c in categories]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/categories", status_code=status.HTTP_201_CREATED)
async def create_income_category(
    payload: IncomeCategoryCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    category = await service.create_category(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"category": category.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/categories/{category_id}")
async def update_income_category(
    category_id: str,
    payload: IncomeCategoryUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    category = await service.update_category(
        user_id=auth.user_id, category_id=category_id, payload=payload
    )
    return {
        "success": True,
        "data": {"category": category.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/categories/{category_id}")
async def delete_income_category(
    category_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    await service.delete_category(user_id=auth.user_id, category_id=category_id)
    return {
        "success": True,
        "data": {"message": "Income category deleted"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/recurring", status_code=status.HTTP_201_CREATED)
async def create_recurring_income(
    payload: RecurringIncomeCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    recurring = await service.create_recurring(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"recurring": recurring.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/recurring")
async def list_recurring_income(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    items = await service.list_recurring(user_id=auth.user_id)
    return {
        "success": True,
        "data": {"items": [r.model_dump(mode="json") for r in items]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/recurring/{recurring_id}")
async def update_recurring_income(
    recurring_id: str,
    payload: RecurringIncomeUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    recurring = await service.update_recurring(
        user_id=auth.user_id, recurring_id=recurring_id, payload=payload
    )
    return {
        "success": True,
        "data": {"recurring": recurring.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/recurring/{recurring_id}")
async def delete_recurring_income(
    recurring_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    await service.delete_recurring(user_id=auth.user_id, recurring_id=recurring_id)
    return {
        "success": True,
        "data": {"message": "Recurring income schedule deleted"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_income(
    payload: IncomeCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    income = await service.create_income(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"income": income.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("")
async def list_income(
    request: Request,
    q: str | None = Query(default=None, max_length=100),
    category_id: str | None = Query(default=None, min_length=24, max_length=24),
    account_id: str | None = Query(default=None, min_length=24, max_length=24),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    min_amount_minor: int | None = Query(default=None, ge=0),
    max_amount_minor: int | None = Query(default=None, ge=0),
    sort_by: Literal["occurred_at", "amount_minor", "title"] = Query(default="occurred_at"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    data = await service.list_income(
        user_id=auth.user_id,
        q=q,
        category_id=category_id,
        account_id=account_id,
        start_date=start_date,
        end_date=end_date,
        min_amount_minor=min_amount_minor,
        max_amount_minor=max_amount_minor,
        sort_by=sort_by,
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


@router.get("/{income_id}")
async def get_income(
    income_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    income = await service.get_income(user_id=auth.user_id, income_id=income_id)
    return {
        "success": True,
        "data": {"income": income.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/{income_id}")
async def update_income(
    income_id: str,
    payload: IncomeUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    income = await service.update_income(user_id=auth.user_id, income_id=income_id, payload=payload)
    return {
        "success": True,
        "data": {"income": income.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/{income_id}")
async def delete_income(
    income_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: IncomeService = Depends(get_income_service),
) -> dict[str, object]:
    await service.delete_income(user_id=auth.user_id, income_id=income_id)
    return {
        "success": True,
        "data": {"message": "Income transaction reversed and archived"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }

