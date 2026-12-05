from datetime import date
from typing import Annotated

from app.api.dependencies import AuthenticatedContext, get_analytics_service, get_current_auth
from app.schemas.analytics import AnalyticsDatePreset, ReportType, TrendGranularity
from app.services.analytics_service import AnalyticsService
from fastapi import APIRouter, Depends, Query, Request

router = APIRouter(tags=["Analytics & Reports"])


@router.get("/analytics/overview")
async def get_analytics_overview(
    request: Request,
    preset: AnalyticsDatePreset = Query(default="this_month"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_overview(
        user_id=auth.user_id,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics/income")
async def get_income_analytics(
    request: Request,
    preset: AnalyticsDatePreset = Query(default="last_6_months"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_income_analytics(
        user_id=auth.user_id,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics/expenses")
async def get_expense_analytics(
    request: Request,
    preset: AnalyticsDatePreset = Query(default="last_6_months"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_expense_analytics(
        user_id=auth.user_id,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics/cash-flow")
async def get_cash_flow_analytics(
    request: Request,
    preset: AnalyticsDatePreset = Query(default="last_6_months"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_cash_flow_analytics(
        user_id=auth.user_id,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics/savings")
async def get_savings_analytics(
    request: Request,
    preset: AnalyticsDatePreset = Query(default="this_year"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_savings_analytics(
        user_id=auth.user_id,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics/categories")
async def get_categories_analytics(
    request: Request,
    preset: AnalyticsDatePreset = Query(default="this_month"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_categories_analytics(
        user_id=auth.user_id,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics/accounts")
async def get_accounts_analytics(
    request: Request,
    preset: AnalyticsDatePreset = Query(default="this_month"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_accounts_analytics(
        user_id=auth.user_id,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics/budgets")
async def get_budgets_analytics(
    request: Request,
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_budget_analytics(user_id=auth.user_id, currency=currency)
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics/trends")
async def get_trends_analytics(
    request: Request,
    preset: AnalyticsDatePreset = Query(default="last_6_months"),
    granularity: TrendGranularity = Query(default="monthly"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_trends_analytics(
        user_id=auth.user_id,
        preset=preset,
        granularity=granularity,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics/comparison")
async def get_period_comparison(
    request: Request,
    preset: AnalyticsDatePreset = Query(default="this_month"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    compare_start_date: date | None = Query(default=None),
    compare_end_date: date | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_period_comparison(
        user_id=auth.user_id,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        compare_start_date=compare_start_date,
        compare_end_date=compare_end_date,
        currency=currency,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics/insights")
async def get_financial_insights(
    request: Request,
    preset: AnalyticsDatePreset = Query(default="this_month"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_insights(
        user_id=auth.user_id,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/reports")
async def get_financial_report(
    request: Request,
    report_type: ReportType = Query(default="expense"),
    preset: AnalyticsDatePreset = Query(default="this_month"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category_id: str | None = Query(default=None),
    account_id: str | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, object]:
    data = await service.get_report(
        user_id=auth.user_id,
        report_type=report_type,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        category_id=category_id,
        account_id=account_id,
        currency=currency,
        page=page,
        page_size=page_size,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
