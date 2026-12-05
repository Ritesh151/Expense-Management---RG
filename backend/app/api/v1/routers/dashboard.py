from datetime import date
from typing import Annotated, Literal

from app.api.dependencies import (
    AuthenticatedContext,
    get_current_auth,
    get_dashboard_service,
)
from app.middleware.rate_limit import rate_limit_dependency
from app.services.dashboard_service import DashboardService
from app.utils.date_ranges import DatePeriodPreset
from fastapi import APIRouter, Depends, Query, Request, Response

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
    dependencies=[
        Depends(rate_limit_dependency(scope="dashboard_read", max_requests=120, window_seconds=60))
    ],
)


def _apply_private_cache_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store, max-age=0"
    response.headers["Pragma"] = "no-cache"


@router.get("/summary")
async def get_dashboard_summary(
    request: Request,
    response: Response,
    period: DatePeriodPreset = Query(default=DatePeriodPreset.THIS_MONTH),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone: str | None = Query(default=None, max_length=64),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: DashboardService = Depends(get_dashboard_service),
) -> dict[str, object]:
    _apply_private_cache_headers(response)
    data = await service.get_summary(
        user_id=auth.user_id,
        period=period,
        timezone_override=timezone,
        currency_override=currency,
        start_date=start_date,
        end_date=end_date,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/cash-flow")
async def get_dashboard_cash_flow(
    request: Request,
    response: Response,
    period: DatePeriodPreset = Query(default=DatePeriodPreset.LAST_3_MONTHS),
    granularity: Literal["day", "week", "month"] | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone: str | None = Query(default=None, max_length=64),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: DashboardService = Depends(get_dashboard_service),
) -> dict[str, object]:
    _apply_private_cache_headers(response)
    data = await service.get_cash_flow(
        user_id=auth.user_id,
        period=period,
        granularity=granularity,
        timezone_override=timezone,
        currency_override=currency,
        start_date=start_date,
        end_date=end_date,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/income-expenses")
async def get_dashboard_income_expenses(
    request: Request,
    response: Response,
    period: DatePeriodPreset = Query(default=DatePeriodPreset.THIS_YEAR),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone: str | None = Query(default=None, max_length=64),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: DashboardService = Depends(get_dashboard_service),
) -> dict[str, object]:
    _apply_private_cache_headers(response)
    data = await service.get_income_expenses(
        user_id=auth.user_id,
        period=period,
        timezone_override=timezone,
        currency_override=currency,
        start_date=start_date,
        end_date=end_date,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/spending-trends")
async def get_dashboard_spending_trends(
    request: Request,
    response: Response,
    period: DatePeriodPreset = Query(default=DatePeriodPreset.THIS_MONTH),
    granularity: Literal["day", "week", "month"] | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone: str | None = Query(default=None, max_length=64),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: DashboardService = Depends(get_dashboard_service),
) -> dict[str, object]:
    _apply_private_cache_headers(response)
    data = await service.get_spending_trends(
        user_id=auth.user_id,
        period=period,
        granularity=granularity,
        timezone_override=timezone,
        currency_override=currency,
        start_date=start_date,
        end_date=end_date,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/category-breakdown")
async def get_dashboard_category_breakdown(
    request: Request,
    response: Response,
    period: DatePeriodPreset = Query(default=DatePeriodPreset.THIS_MONTH),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone: str | None = Query(default=None, max_length=64),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: DashboardService = Depends(get_dashboard_service),
) -> dict[str, object]:
    _apply_private_cache_headers(response)
    data = await service.get_category_breakdown(
        user_id=auth.user_id,
        period=period,
        timezone_override=timezone,
        currency_override=currency,
        start_date=start_date,
        end_date=end_date,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/recent-transactions")
async def get_dashboard_recent_transactions(
    request: Request,
    response: Response,
    period: DatePeriodPreset = Query(default=DatePeriodPreset.THIS_MONTH),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone: str | None = Query(default=None, max_length=64),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: DashboardService = Depends(get_dashboard_service),
) -> dict[str, object]:
    _apply_private_cache_headers(response)
    data = await service.get_recent_transactions(
        user_id=auth.user_id,
        period=period,
        page=page,
        page_size=page_size,
        sort_order=sort_order,
        timezone_override=timezone,
        currency_override=currency,
        start_date=start_date,
        end_date=end_date,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/budget-overview")
async def get_dashboard_budget_overview(
    request: Request,
    response: Response,
    period: DatePeriodPreset = Query(default=DatePeriodPreset.THIS_MONTH),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone: str | None = Query(default=None, max_length=64),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: DashboardService = Depends(get_dashboard_service),
) -> dict[str, object]:
    _apply_private_cache_headers(response)
    data = await service.get_budget_overview(
        user_id=auth.user_id,
        period=period,
        timezone_override=timezone,
        currency_override=currency,
        start_date=start_date,
        end_date=end_date,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
