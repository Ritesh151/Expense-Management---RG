from typing import Annotated, Literal

from app.api.dependencies import AuthenticatedContext, get_budget_service, get_current_auth
from app.schemas.budgets import (
    BudgetCreate,
    BudgetDuplicateRequest,
    BudgetSettingsUpdate,
    BudgetUpdate,
)
from app.services.budget_service import BudgetService
from fastapi import APIRouter, Depends, Query, Request, status

router = APIRouter(prefix="/budgets", tags=["Budgets"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_budget(
    payload: BudgetCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    budget = await service.create_budget(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"budget": budget.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("")
async def list_budgets(
    request: Request,
    status_filter: Literal["active", "upcoming", "completed", "archived"] | None = Query(
        default=None, alias="status"
    ),
    budget_type: Literal["monthly", "weekly", "yearly", "custom", "category", "overall"]
    | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    q: str | None = Query(default=None, max_length=80),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    data = await service.list_budgets(
        user_id=auth.user_id,
        status_filter=status_filter,
        budget_type=budget_type,
        currency=currency,
        search=q,
        page=page,
        page_size=page_size,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics")
async def get_budget_analytics(
    request: Request,
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    analytics = await service.get_analytics(user_id=auth.user_id, currency=currency)
    return {
        "success": True,
        "data": analytics.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/categories")
async def get_category_budgets(
    request: Request,
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    items = await service.list_category_budgets(user_id=auth.user_id, currency=currency)
    return {
        "success": True,
        "data": {"categories": [c.model_dump(mode="json") for c in items]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/alerts")
async def list_budget_alerts(
    request: Request,
    unread_only: bool = Query(default=False),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    alerts = await service.list_alerts(user_id=auth.user_id, unread_only=unread_only)
    return {
        "success": True,
        "data": {"alerts": [a.model_dump(mode="json") for a in alerts]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/alerts/{alert_id}/read")
async def mark_budget_alert_read(
    alert_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    await service.mark_alert_read(user_id=auth.user_id, alert_id=alert_id)
    return {
        "success": True,
        "data": {"message": "Alert marked as read"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/settings")
async def get_budget_settings(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    settings = await service.get_settings(user_id=auth.user_id)
    return {
        "success": True,
        "data": {"settings": settings.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/settings")
async def update_budget_settings(
    payload: BudgetSettingsUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    settings = await service.update_settings(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"settings": settings.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{budget_id}")
async def get_budget(
    budget_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    budget = await service.get_budget(user_id=auth.user_id, budget_id=budget_id)
    return {
        "success": True,
        "data": {"budget": budget.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/{budget_id}")
async def update_budget(
    budget_id: str,
    payload: BudgetUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    budget = await service.update_budget(user_id=auth.user_id, budget_id=budget_id, payload=payload)
    return {
        "success": True,
        "data": {"budget": budget.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/{budget_id}")
async def delete_budget(
    budget_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    message = await service.delete_or_archive_budget(user_id=auth.user_id, budget_id=budget_id)
    return {
        "success": True,
        "data": {"message": message},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/{budget_id}/duplicate", status_code=status.HTTP_201_CREATED)
async def duplicate_budget(
    budget_id: str,
    payload: BudgetDuplicateRequest,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    budget = await service.duplicate_budget(
        user_id=auth.user_id, budget_id=budget_id, payload=payload
    )
    return {
        "success": True,
        "data": {"budget": budget.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{budget_id}/summary")
async def get_budget_summary(
    budget_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: BudgetService = Depends(get_budget_service),
) -> dict[str, object]:
    summary = await service.get_budget_summary(user_id=auth.user_id, budget_id=budget_id)
    return {
        "success": True,
        "data": summary.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
