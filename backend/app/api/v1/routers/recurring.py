from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from app.api.dependencies import AuthenticatedContext, get_current_auth, get_recurring_service
from app.schemas.recurring import RecurringRuleCreate, RecurringRuleUpdate
from app.services.recurring_service import RecurringService
from fastapi import APIRouter, Depends, Query, Request, status

router = APIRouter(prefix="/recurring", tags=["Recurring & Automation"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_recurring_rule(
    payload: RecurringRuleCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    rule = await service.create_rule(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"rule": rule.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("")
async def list_recurring_rules(
    request: Request,
    type: Literal["income", "expense"] | None = Query(default=None),
    rule_status: Literal["active", "paused", "cancelled", "ended"] | None = Query(
        default=None, alias="status"
    ),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    summary = await service.get_dashboard_summary(
        user_id=auth.user_id, tx_type=type, status_filter=rule_status
    )
    return {
        "success": True,
        "data": summary.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/calendar")
async def get_recurring_calendar(
    request: Request,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    today = datetime.now(UTC).date()
    s_d = start_date or today.replace(day=1)
    e_d = end_date or (s_d + timedelta(days=30))
    cal = await service.get_calendar(user_id=auth.user_id, start_date=s_d, end_date=e_d)
    return {
        "success": True,
        "data": cal.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/forecast")
async def get_recurring_forecast(
    request: Request,
    horizon_days: Annotated[int, Query(ge=1, le=365)] = 30,
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    forecast = await service.get_forecast(
        user_id=auth.user_id, horizon_days=horizon_days, currency=currency
    )
    return {
        "success": True,
        "data": forecast.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/occurrences")
async def list_recurring_occurrences(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    items = await service.get_history(user_id=auth.user_id)
    return {
        "success": True,
        "data": {"occurrences": [i.model_dump(mode="json") for i in items]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{recurring_id}")
async def get_recurring_rule(
    recurring_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    rule = await service.get_rule(user_id=auth.user_id, recurring_id=recurring_id)
    return {
        "success": True,
        "data": {"rule": rule.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/{recurring_id}")
async def update_recurring_rule(
    recurring_id: str,
    payload: RecurringRuleUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    rule = await service.update_rule(
        user_id=auth.user_id, recurring_id=recurring_id, payload=payload
    )
    return {
        "success": True,
        "data": {"rule": rule.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/{recurring_id}")
async def cancel_recurring_rule(
    recurring_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    await service.set_rule_status(
        user_id=auth.user_id,
        recurring_id=recurring_id,
        new_status="cancelled",
        soft_delete=True,
    )
    return {
        "success": True,
        "data": {"message": "Recurring schedule cancelled"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/{recurring_id}/pause")
async def pause_recurring_rule(
    recurring_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    rule = await service.set_rule_status(
        user_id=auth.user_id, recurring_id=recurring_id, new_status="paused"
    )
    return {
        "success": True,
        "data": {"rule": rule.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/{recurring_id}/resume")
async def resume_recurring_rule(
    recurring_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    rule = await service.set_rule_status(
        user_id=auth.user_id, recurring_id=recurring_id, new_status="active"
    )
    return {
        "success": True,
        "data": {"rule": rule.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/{recurring_id}/skip-next")
async def skip_next_recurring_occurrence(
    recurring_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    rule = await service.skip_next_occurrence(user_id=auth.user_id, recurring_id=recurring_id)
    return {
        "success": True,
        "data": {"rule": rule.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{recurring_id}/history")
async def get_recurring_rule_history(
    recurring_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: RecurringService = Depends(get_recurring_service),
) -> dict[str, object]:
    items = await service.get_history(user_id=auth.user_id, recurring_id=recurring_id)
    return {
        "success": True,
        "data": {"history": [i.model_dump(mode="json") for i in items]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
