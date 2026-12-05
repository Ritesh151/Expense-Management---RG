from datetime import UTC, date, datetime
from decimal import ROUND_HALF_EVEN, Decimal
from math import ceil
from typing import Literal
from zoneinfo import ZoneInfo

from bson import ObjectId

from app.core.currency import get_currency_exponent, get_currency_symbol
from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import (
    BudgetOverviewItem,
    BudgetOverviewResponse,
    CashFlowPoint,
    CashFlowResponse,
    CategoryBreakdownItem,
    CategoryBreakdownResponse,
    DashboardSummaryResponse,
    IncomeExpenseResponse,
    PeriodComparison,
    RecentTransactionItem,
    RecentTransactionsResponse,
    SpendingTrendPoint,
    SpendingTrendResponse,
)
from app.utils.date_ranges import DatePeriodPreset, DateWindow, resolve_date_window

_FALLBACK_CATEGORY_COLORS = [
    "#577A62",
    "#718BA8",
    "#C69A50",
    "#B96B65",
    "#8E9B90",
    "#A3A49D",
]


def _round_percent(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    ratio = (Decimal(numerator) * Decimal(100)) / Decimal(denominator)
    return float(ratio.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))


def _build_comparison(current_minor: int, previous_minor: int) -> PeriodComparison:
    delta = current_minor - previous_minor
    if previous_minor == 0:
        delta_pct: float | None = None
    else:
        pct = (Decimal(delta) * Decimal(100)) / Decimal(abs(previous_minor))
        delta_pct = float(pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))

    trend: Literal["up", "down", "neutral"] = (
        "up" if delta > 0 else "down" if delta < 0 else "neutral"
    )
    return PeriodComparison(
        current_minor=current_minor,
        previous_minor=previous_minor,
        delta_minor=delta,
        delta_percent=delta_pct,
        trend=trend,
    )


def _net_expense(gross_expense_minor: int, refund_minor: int) -> int:
    return max(0, gross_expense_minor - refund_minor)


def _resolve_granularity(
    period: DatePeriodPreset,
    window: DateWindow,
    requested: Literal["day", "week", "month"] | None,
) -> Literal["day", "week", "month"]:
    if requested is not None:
        return requested
    if period in (
        DatePeriodPreset.TODAY,
        DatePeriodPreset.THIS_WEEK,
        DatePeriodPreset.THIS_MONTH,
        DatePeriodPreset.LAST_MONTH,
    ):
        return "day"
    if period in (DatePeriodPreset.LAST_3_MONTHS, DatePeriodPreset.THIS_YEAR):
        return "month"
    span_days = (window.local_end_date_inclusive - window.local_start_date).days + 1
    if span_days <= 45:
        return "day"
    if span_days <= 120:
        return "week"
    return "month"


def _date_format_for_granularity(granularity: Literal["day", "week", "month"]) -> str:
    if granularity == "day":
        return "%Y-%m-%d"
    if granularity == "week":
        return "%G-W%V"
    return "%Y-%m"


class DashboardService:
    """Computes real financial dashboard metrics from MongoDB aggregations."""

    def __init__(self, repo: DashboardRepository) -> None:
        self._repo = repo

    async def _resolve_context(
        self,
        *,
        user_id: ObjectId,
        period: DatePeriodPreset,
        timezone_override: str | None,
        currency_override: str | None,
        start_date: date | None,
        end_date: date | None,
    ) -> tuple[DateWindow, str]:
        prefs = await self._repo.get_user_preferences(user_id)
        timezone_name = timezone_override or prefs["timezone"]
        currency = (currency_override or prefs["default_currency"]).upper()
        window = resolve_date_window(
            period=period,
            timezone_name=timezone_name,
            start_date=start_date,
            end_date=end_date,
            week_starts_on=prefs["week_starts_on"],
        )
        return window, currency

    async def get_summary(
        self,
        *,
        user_id: ObjectId,
        period: DatePeriodPreset,
        timezone_override: str | None = None,
        currency_override: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> DashboardSummaryResponse:
        window, currency = await self._resolve_context(
            user_id=user_id,
            period=period,
            timezone_override=timezone_override,
            currency_override=currency_override,
            start_date=start_date,
            end_date=end_date,
        )

        current_totals = await self._repo.aggregate_period_totals(
            user_id=user_id,
            currency=currency,
            start_utc=window.start_utc,
            end_utc=window.end_utc,
        )
        prev_totals = await self._repo.aggregate_period_totals(
            user_id=user_id,
            currency=currency,
            start_utc=window.prev_start_utc,
            end_utc=window.prev_end_utc,
        )

        current_income = current_totals["gross_income_minor"]
        current_expenses = _net_expense(
            current_totals["gross_expense_minor"],
            current_totals["refund_minor"],
        )
        current_savings = current_income - current_expenses

        prev_income = prev_totals["gross_income_minor"]
        prev_expenses = _net_expense(
            prev_totals["gross_expense_minor"],
            prev_totals["refund_minor"],
        )
        prev_savings = prev_income - prev_expenses

        current_balance = await self._repo.aggregate_net_balance_minor(
            user_id=user_id,
            currency=currency,
            as_of_utc=window.end_utc,
        )
        prev_balance = await self._repo.aggregate_net_balance_minor(
            user_id=user_id,
            currency=currency,
            as_of_utc=window.start_utc,
        )

        savings_rate = (
            _round_percent(current_savings, current_income) if current_income > 0 else 0.0
        )

        if current_income == 0 and current_expenses == 0:
            health: Literal["healthy", "balanced", "deficit", "no_activity"] = "no_activity"
        elif current_savings > 0:
            health = "healthy"
        elif current_savings == 0:
            health = "balanced"
        else:
            health = "deficit"

        return DashboardSummaryResponse(
            period=period,
            start_date=window.local_start_date,
            end_date=window.local_end_date_inclusive,
            timezone=window.timezone,
            currency=currency,
            currency_symbol=get_currency_symbol(currency),
            minor_unit_exponent=get_currency_exponent(currency),
            total_balance=_build_comparison(current_balance, prev_balance),
            total_income=_build_comparison(current_income, prev_income),
            total_expenses=_build_comparison(current_expenses, prev_expenses),
            net_savings=_build_comparison(current_savings, prev_savings),
            savings_rate_percent=savings_rate,
            health_status=health,
        )

    async def get_cash_flow(
        self,
        *,
        user_id: ObjectId,
        period: DatePeriodPreset,
        granularity: Literal["day", "week", "month"] | None = None,
        timezone_override: str | None = None,
        currency_override: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> CashFlowResponse:
        window, currency = await self._resolve_context(
            user_id=user_id,
            period=period,
            timezone_override=timezone_override,
            currency_override=currency_override,
            start_date=start_date,
            end_date=end_date,
        )
        resolved_granularity = _resolve_granularity(period, window, granularity)
        date_format = _date_format_for_granularity(resolved_granularity)

        rows = await self._repo.aggregate_cash_flow_series(
            user_id=user_id,
            currency=currency,
            start_utc=window.start_utc,
            end_utc=window.end_utc,
            timezone_name=window.timezone,
            date_format=date_format,
        )

        points: list[CashFlowPoint] = []
        for row in rows:
            bucket = str(row["_id"])
            income = int(row.get("gross_income_minor", 0))
            expense = _net_expense(
                int(row.get("gross_expense_minor", 0)),
                int(row.get("refund_minor", 0)),
            )
            points.append(
                CashFlowPoint(
                    bucket=bucket,
                    label=bucket,
                    income_minor=income,
                    expense_minor=expense,
                    net_cash_flow_minor=income - expense,
                )
            )

        return CashFlowResponse(
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            granularity=resolved_granularity,
            points=points,
        )

    async def get_income_expenses(
        self,
        *,
        user_id: ObjectId,
        period: DatePeriodPreset,
        timezone_override: str | None = None,
        currency_override: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> IncomeExpenseResponse:
        cash_flow = await self.get_cash_flow(
            user_id=user_id,
            period=period,
            granularity="month",
            timezone_override=timezone_override,
            currency_override=currency_override,
            start_date=start_date,
            end_date=end_date,
        )
        return IncomeExpenseResponse(
            currency=cash_flow.currency,
            minor_unit_exponent=cash_flow.minor_unit_exponent,
            points=cash_flow.points,
        )

    async def get_spending_trends(
        self,
        *,
        user_id: ObjectId,
        period: DatePeriodPreset,
        granularity: Literal["day", "week", "month"] | None = None,
        timezone_override: str | None = None,
        currency_override: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> SpendingTrendResponse:
        cash_flow = await self.get_cash_flow(
            user_id=user_id,
            period=period,
            granularity=granularity,
            timezone_override=timezone_override,
            currency_override=currency_override,
            start_date=start_date,
            end_date=end_date,
        )
        return SpendingTrendResponse(
            currency=cash_flow.currency,
            minor_unit_exponent=cash_flow.minor_unit_exponent,
            granularity=cash_flow.granularity,
            points=[
                SpendingTrendPoint(
                    bucket=p.bucket,
                    label=p.label,
                    expense_minor=p.expense_minor,
                )
                for p in cash_flow.points
            ],
        )

    async def get_category_breakdown(
        self,
        *,
        user_id: ObjectId,
        period: DatePeriodPreset,
        timezone_override: str | None = None,
        currency_override: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> CategoryBreakdownResponse:
        window, currency = await self._resolve_context(
            user_id=user_id,
            period=period,
            timezone_override=timezone_override,
            currency_override=currency_override,
            start_date=start_date,
            end_date=end_date,
        )
        rows = await self._repo.aggregate_category_breakdown(
            user_id=user_id,
            currency=currency,
            start_utc=window.start_utc,
            end_utc=window.end_utc,
        )

        items_raw: list[tuple[str | None, str, str, int]] = []
        total_expense = 0
        for idx, row in enumerate(rows):
            net = _net_expense(
                int(row.get("gross_expense_minor", 0)),
                int(row.get("refund_minor", 0)),
            )
            if net <= 0:
                continue
            cat_list = row.get("category") or []
            cat_doc = cat_list[0] if cat_list else None
            cat_name = str(cat_doc.get("name", "Uncategorized")) if cat_doc else "Uncategorized"
            color = (
                str(cat_doc.get("color"))
                if cat_doc and cat_doc.get("color")
                else _FALLBACK_CATEGORY_COLORS[idx % len(_FALLBACK_CATEGORY_COLORS)]
            )
            cat_id = str(row["_id"]) if row.get("_id") is not None else None
            items_raw.append((cat_id, cat_name, color, net))
            total_expense += net

        items_raw.sort(key=lambda item: item[3], reverse=True)
        categories = [
            CategoryBreakdownItem(
                category_id=cat_id,
                category_name=cat_name,
                color=color,
                amount_minor=net,
                percentage=_round_percent(net, total_expense),
            )
            for cat_id, cat_name, color, net in items_raw
        ]

        return CategoryBreakdownResponse(
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            total_expense_minor=total_expense,
            categories=categories,
        )

    async def get_recent_transactions(
        self,
        *,
        user_id: ObjectId,
        period: DatePeriodPreset,
        page: int = 1,
        page_size: int = 10,
        sort_order: Literal["asc", "desc"] = "desc",
        timezone_override: str | None = None,
        currency_override: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> RecentTransactionsResponse:
        window, currency = await self._resolve_context(
            user_id=user_id,
            period=period,
            timezone_override=timezone_override,
            currency_override=currency_override,
            start_date=start_date,
            end_date=end_date,
        )

        docs, total_items = await self._repo.list_recent_transactions(
            user_id=user_id,
            currency=currency,
            start_utc=window.start_utc,
            end_utc=window.end_utc,
            page=page,
            page_size=page_size,
            sort_order=-1 if sort_order == "desc" else 1,
        )

        items: list[RecentTransactionItem] = []
        for doc in docs:
            cat_docs = doc.get("category_doc") or []
            acct_docs = doc.get("account_doc") or []
            cat_name = (
                str(cat_docs[0].get("name", "Uncategorized"))
                if cat_docs
                else ("Transfer" if doc.get("type") == "transfer" else "Uncategorized")
            )
            acct_name = str(acct_docs[0].get("name", "Account")) if acct_docs else "Account"
            tx_currency = str(doc.get("currency", currency)).upper()
            items.append(
                RecentTransactionItem(
                    id=str(doc["_id"]),
                    title=str(doc.get("title", "Transaction")),
                    category_name=cat_name,
                    account_name=acct_name,
                    occurred_at=doc["occurred_at"],
                    type=doc["type"],
                    status=doc.get("status", "posted"),
                    is_refund=bool(doc.get("is_refund", False)),
                    amount_minor=int(doc["amount_minor"]),
                    currency=tx_currency,
                    minor_unit_exponent=get_currency_exponent(tx_currency),
                )
            )

        total_pages = max(1, ceil(total_items / page_size)) if total_items > 0 else 1
        return RecentTransactionsResponse(
            items=items,
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
        )

    async def get_budget_overview(
        self,
        *,
        user_id: ObjectId,
        period: DatePeriodPreset,
        timezone_override: str | None = None,
        currency_override: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> BudgetOverviewResponse:
        window, currency = await self._resolve_context(
            user_id=user_id,
            period=period,
            timezone_override=timezone_override,
            currency_override=currency_override,
            start_date=start_date,
            end_date=end_date,
        )

        year_str, month_str = window.target_month.split("-")
        tz = ZoneInfo(window.timezone)
        m_year, m_month = int(year_str), int(month_str)
        m_start_local = datetime(m_year, m_month, 1, 0, 0, 0, tzinfo=tz)
        next_y, next_m = (m_year + 1, 1) if m_month == 12 else (m_year, m_month + 1)
        m_end_local = datetime(next_y, next_m, 1, 0, 0, 0, tzinfo=tz)

        budgets, spent_by_cat, cat_names = await self._repo.get_budget_overview_rows(
            user_id=user_id,
            currency=currency,
            target_month=window.target_month,
            month_start_utc=m_start_local.astimezone(UTC),
            month_end_utc=m_end_local.astimezone(UTC),
        )

        items: list[BudgetOverviewItem] = []
        total_limit = 0
        total_spent = 0

        for b in budgets:
            cat_oid = b.get("category_id")
            limit_minor = int(b["limit_minor"])
            spent_minor = spent_by_cat.get(cat_oid, 0)
            remaining_minor = limit_minor - spent_minor
            utilization = _round_percent(spent_minor, limit_minor)
            status_val: Literal["on_track", "warning", "exceeded"] = (
                "exceeded"
                if utilization >= 100.0
                else "warning"
                if utilization >= 80.0
                else "on_track"
            )
            cat_name = (
                cat_names.get(cat_oid, "Category")
                if cat_oid is not None
                else "Overall Monthly Budget"
            )
            items.append(
                BudgetOverviewItem(
                    budget_id=str(b["_id"]),
                    category_id=str(cat_oid) if cat_oid is not None else None,
                    category_name=cat_name,
                    month=window.target_month,
                    limit_minor=limit_minor,
                    spent_minor=spent_minor,
                    remaining_minor=remaining_minor,
                    utilization_percent=utilization,
                    status=status_val,
                )
            )
            total_limit += limit_minor
            total_spent += spent_minor

        return BudgetOverviewResponse(
            month=window.target_month,
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            total_limit_minor=total_limit,
            total_spent_minor=total_spent,
            total_remaining_minor=total_limit - total_spent,
            items=items,
        )
