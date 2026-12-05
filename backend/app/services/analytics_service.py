import calendar
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from bson import ObjectId
from fastapi import status

from app.core.currency import get_currency_exponent
from app.core.exceptions import AppException
from app.repositories.analytics_repository import AnalyticsRepository
from app.schemas.analytics import (
    AccountAnalyticsItem,
    AccountsAnalyticsResponse,
    AnalyticsDatePreset,
    AnalyticsPeriodMeta,
    AnalyticsSeriesPoint,
    CashFlowAnalyticsResponse,
    CategoriesAnalyticsResponse,
    CategoryAnalyticsItem,
    ComparisonMetric,
    ExpenseAnalyticsResponse,
    FinancialInsight,
    FinancialReportResponse,
    IncomeAnalyticsResponse,
    InsightsAnalyticsResponse,
    MerchantSpendItem,
    OverviewAnalyticsResponse,
    PaymentMethodSlice,
    PeriodComparisonResponse,
    ReportRow,
    ReportType,
    SavingsAnalyticsResponse,
    TopTransactionRow,
    TrendGranularity,
    TrendsAnalyticsResponse,
    TrendSignal,
)
from app.schemas.budgets import BudgetAnalyticsResponse
from app.services.account_service import AccountService
from app.services.budget_service import BudgetService
from app.utils.date_ranges import validate_timezone


def _parse_oid(raw: str | None, label: str = "identifier") -> ObjectId | None:
    if raw is None or raw == "":
        return None
    if not ObjectId.is_valid(raw):
        raise AppException(
            code="INVALID_ID",
            message=f"Invalid {label}",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return ObjectId(raw)


def _pct(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    val = (Decimal(numerator) * Decimal(100)) / Decimal(denominator)
    return float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _share_pct(part: int, total: int) -> float:
    if total <= 0:
        return 0.0
    val = (Decimal(part) * Decimal(100)) / Decimal(total)
    return float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _change_pct(current: int, previous: int) -> float | None:
    if previous <= 0:
        return None
    val = (Decimal(current - previous) * Decimal(100)) / Decimal(previous)
    return float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _shift_months(year: int, month: int, delta: int) -> tuple[int, int]:
    total = (year * 12 + (month - 1)) + delta
    y, m_zero = divmod(total, 12)
    return y, m_zero + 1


def _resolve_analytics_window(
    *,
    preset: AnalyticsDatePreset,
    start_date: date | None,
    end_date: date | None,
    tz_name: str,
    week_starts_on: str,
    now_utc: datetime,
) -> tuple[datetime, datetime, datetime, datetime, date, date]:
    tz = validate_timezone(tz_name)
    today = now_utc.astimezone(tz).date()

    def _bounds(s: date, e: date) -> tuple[datetime, datetime]:
        s_dt = datetime(s.year, s.month, s.day, 0, 0, 0, tzinfo=tz)
        e_next = e + timedelta(days=1)
        e_dt = datetime(e_next.year, e_next.month, e_next.day, 0, 0, 0, tzinfo=tz)
        return s_dt.astimezone(UTC), e_dt.astimezone(UTC)

    if preset == "custom":
        if start_date is None or end_date is None:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="Both start_date and end_date are required for custom range",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if end_date < start_date:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="end_date must not precede start_date",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        span = (end_date - start_date).days + 1
        if span > 1830:
            raise AppException(
                code="DATE_RANGE_TOO_LARGE",
                message="Custom date range cannot exceed 5 years",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        s_d, e_d = start_date, end_date
        prev_e_d = s_d - timedelta(days=1)
        prev_s_d = prev_e_d - timedelta(days=span - 1)
    elif preset == "this_week":
        start_wd = 6 if week_starts_on == "sunday" else 0
        days_since = (today.weekday() - start_wd) % 7
        s_d = today - timedelta(days=days_since)
        e_d = s_d + timedelta(days=6)
        prev_s_d = s_d - timedelta(days=7)
        prev_e_d = s_d - timedelta(days=1)
    elif preset == "last_month":
        y, m = _shift_months(today.year, today.month, -1)
        s_d = date(y, m, 1)
        e_d = date(y, m, calendar.monthrange(y, m)[1])
        py, pm = _shift_months(y, m, -1)
        prev_s_d = date(py, pm, 1)
        prev_e_d = date(py, pm, calendar.monthrange(py, pm)[1])
    elif preset == "last_3_months":
        y, m = _shift_months(today.year, today.month, -2)
        s_d = date(y, m, 1)
        e_d = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
        py, pm = _shift_months(y, m, -3)
        pey, pem = _shift_months(y, m, -1)
        prev_s_d = date(py, pm, 1)
        prev_e_d = date(pey, pem, calendar.monthrange(pey, pem)[1])
    elif preset == "last_6_months":
        y, m = _shift_months(today.year, today.month, -5)
        s_d = date(y, m, 1)
        e_d = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
        py, pm = _shift_months(y, m, -6)
        pey, pem = _shift_months(y, m, -1)
        prev_s_d = date(py, pm, 1)
        prev_e_d = date(pey, pem, calendar.monthrange(pey, pem)[1])
    elif preset == "this_year":
        s_d = date(today.year, 1, 1)
        e_d = date(today.year, 12, 31)
        prev_s_d = date(today.year - 1, 1, 1)
        prev_e_d = date(today.year - 1, 12, 31)
    elif preset == "last_year":
        s_d = date(today.year - 1, 1, 1)
        e_d = date(today.year - 1, 12, 31)
        prev_s_d = date(today.year - 2, 1, 1)
        prev_e_d = date(today.year - 2, 12, 31)
    else:  # this_month
        s_d = date(today.year, today.month, 1)
        e_d = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
        py, pm = _shift_months(today.year, today.month, -1)
        prev_s_d = date(py, pm, 1)
        prev_e_d = date(py, pm, calendar.monthrange(py, pm)[1])

    start_utc, end_utc = _bounds(s_d, e_d)
    prev_start_utc, prev_end_utc = _bounds(prev_s_d, prev_e_d)
    return start_utc, end_utc, prev_start_utc, prev_end_utc, s_d, e_d


class AnalyticsService:
    """Authoritative financial analytics and reporting service."""

    def __init__(
        self,
        *,
        repo: AnalyticsRepository,
        account_service: AccountService,
        budget_service: BudgetService,
    ) -> None:
        self._repo = repo
        self._account_service = account_service
        self._budget_service = budget_service

    async def _resolve_context(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset,
        start_date: date | None,
        end_date: date | None,
        currency_override: str | None,
    ) -> tuple[AnalyticsPeriodMeta, datetime, datetime, datetime, datetime]:
        prefs = await self._repo.get_user_preferences(user_id)
        currency = (currency_override or prefs["default_currency"]).upper()
        tz_name = prefs["timezone"]
        currencies_present = await self._repo.list_distinct_currencies(user_id)
        start_utc, end_utc, prev_start_utc, prev_end_utc, s_d, e_d = _resolve_analytics_window(
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            tz_name=tz_name,
            week_starts_on=prefs["week_starts_on"],
            now_utc=datetime.now(UTC),
        )
        meta = AnalyticsPeriodMeta(
            preset=preset,
            start_date=s_d,
            end_date=e_d,
            timezone=tz_name,
            currency=currency,
            minor_unit_exponent=get_currency_exponent(currency),
            currencies_present=currencies_present,
        )
        return meta, start_utc, end_utc, prev_start_utc, prev_end_utc

    def _to_series_points(self, rows: list[dict[str, Any]]) -> list[AnalyticsSeriesPoint]:
        points: list[AnalyticsSeriesPoint] = []
        for row in rows:
            inc = int(row.get("income_minor", 0))
            exp = max(0, int(row.get("gross_expense_minor", 0)) - int(row.get("refund_minor", 0)))
            net = inc - exp
            points.append(
                AnalyticsSeriesPoint(
                    bucket=str(row["_id"]),
                    income_minor=inc,
                    expense_minor=exp,
                    net_minor=net,
                    savings_rate_pct=_pct(net, inc),
                    transaction_count=int(row.get("tx_count", 0)),
                )
            )
        return points

    async def _build_category_items(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        prev_start_utc: datetime,
        prev_end_utc: datetime,
        kind: str,
        account_id: ObjectId | None = None,
    ) -> list[CategoryAnalyticsItem]:
        curr_rows = await self._repo.aggregate_by_category(
            user_id=user_id,
            currency=currency,
            start_utc=start_utc,
            end_utc=end_utc,
            kind=kind,
            account_id=account_id,
        )
        prev_rows = await self._repo.aggregate_by_category(
            user_id=user_id,
            currency=currency,
            start_utc=prev_start_utc,
            end_utc=prev_end_utc,
            kind=kind,
            account_id=account_id,
        )

        curr_map: dict[ObjectId | None, tuple[int, int]] = {}
        for r in curr_rows:
            net = max(0, int(r.get("gross", 0)) - int(r.get("refund", 0)))
            curr_map[r["_id"]] = (net, int(r.get("tx_count", 0)))

        prev_map: dict[ObjectId | None, int] = {}
        for r in prev_rows:
            prev_map[r["_id"]] = max(0, int(r.get("gross", 0)) - int(r.get("refund", 0)))

        all_cat_ids = [
            cid for cid in set(curr_map.keys()) | set(prev_map.keys()) if cid is not None
        ]
        cat_docs = await self._repo.lookup_categories_map(user_id=user_id, category_ids=all_cat_ids)

        total_amount = sum(v[0] for v in curr_map.values())
        items: list[CategoryAnalyticsItem] = []
        for cid_opt in set(curr_map.keys()) | set(prev_map.keys()):
            amt, cnt = curr_map.get(cid_opt, (0, 0))
            prev_amt = prev_map.get(cid_opt, 0)
            if amt == 0 and prev_amt == 0:
                continue
            cat_doc = cat_docs.get(cid_opt) if cid_opt is not None else None
            avg = int(amt // cnt) if cnt > 0 else 0
            items.append(
                CategoryAnalyticsItem(
                    category_id=str(cid_opt) if cid_opt is not None else None,
                    category_name=str(cat_doc.get("name", "Uncategorized"))
                    if cat_doc
                    else "Uncategorized",
                    color=str(cat_doc.get("color", "#577A62")) if cat_doc else "#577A62",
                    is_archived=not bool(cat_doc.get("is_active", True)) if cat_doc else False,
                    amount_minor=amt,
                    transaction_count=cnt,
                    average_amount_minor=avg,
                    percent_of_total=_share_pct(amt, total_amount),
                    previous_amount_minor=prev_amt,
                    change_pct=_change_pct(amt, prev_amt),
                )
            )
        items.sort(key=lambda x: x.amount_minor, reverse=True)
        return items

    async def get_overview(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset = "this_month",
        start_date: date | None = None,
        end_date: date | None = None,
        currency: str | None = None,
    ) -> OverviewAnalyticsResponse:
        meta, start_utc, end_utc, prev_start_utc, prev_end_utc = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        curr_totals = await self._repo.aggregate_period_totals(
            user_id=user_id, currency=meta.currency, start_utc=start_utc, end_utc=end_utc
        )
        prev_totals = await self._repo.aggregate_period_totals(
            user_id=user_id,
            currency=meta.currency,
            start_utc=prev_start_utc,
            end_utc=prev_end_utc,
        )
        acct_summary = await self._account_service.get_summary(user_id)
        monthly_rows = await self._repo.aggregate_time_series(
            user_id=user_id,
            currency=meta.currency,
            start_utc=start_utc,
            end_utc=end_utc,
            tz_name=meta.timezone,
            date_format="%Y-%m",
        )
        months_count = max(1, len(monthly_rows))
        inc = curr_totals["income_minor"]
        exp = curr_totals["expense_minor"]
        net = inc - exp

        return OverviewAnalyticsResponse(
            period=meta,
            total_income_minor=inc,
            total_expenses_minor=exp,
            net_savings_minor=net,
            savings_rate_pct=_pct(net, inc),
            total_assets_minor=acct_summary.total_assets_minor,
            total_liabilities_minor=acct_summary.total_liabilities_minor,
            net_worth_minor=acct_summary.net_worth_minor,
            avg_monthly_income_minor=int(inc // months_count),
            avg_monthly_expenses_minor=int(exp // months_count),
            previous_income_minor=prev_totals["income_minor"],
            previous_expenses_minor=prev_totals["expense_minor"],
            income_change_pct=_change_pct(inc, prev_totals["income_minor"]),
            expense_change_pct=_change_pct(exp, prev_totals["expense_minor"]),
        )

    async def get_income_analytics(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset = "last_6_months",
        start_date: date | None = None,
        end_date: date | None = None,
        currency: str | None = None,
    ) -> IncomeAnalyticsResponse:
        meta, start_utc, end_utc, prev_start_utc, prev_end_utc = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        totals = await self._repo.aggregate_period_totals(
            user_id=user_id, currency=meta.currency, start_utc=start_utc, end_utc=end_utc
        )
        series = self._to_series_points(
            await self._repo.aggregate_time_series(
                user_id=user_id,
                currency=meta.currency,
                start_utc=start_utc,
                end_utc=end_utc,
                tz_name=meta.timezone,
                date_format="%Y-%m",
            )
        )
        by_cat = await self._build_category_items(
            user_id=user_id,
            currency=meta.currency,
            start_utc=start_utc,
            end_utc=end_utc,
            prev_start_utc=prev_start_utc,
            prev_end_utc=prev_end_utc,
            kind="income",
        )
        acct_analytics = await self.get_accounts_analytics(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency=meta.currency,
        )
        highest = max(series, key=lambda s: s.income_minor) if series else None
        avg_inc = int(totals["income_minor"] // len(series)) if series else totals["income_minor"]
        return IncomeAnalyticsResponse(
            period=meta,
            total_income_minor=totals["income_minor"],
            average_income_minor=avg_inc,
            highest_period=highest,
            series=series,
            by_category=by_cat,
            by_account=acct_analytics.accounts,
        )

    async def get_expense_analytics(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset = "last_6_months",
        start_date: date | None = None,
        end_date: date | None = None,
        currency: str | None = None,
    ) -> ExpenseAnalyticsResponse:
        meta, start_utc, end_utc, prev_start_utc, prev_end_utc = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        totals = await self._repo.aggregate_period_totals(
            user_id=user_id, currency=meta.currency, start_utc=start_utc, end_utc=end_utc
        )
        series = self._to_series_points(
            await self._repo.aggregate_time_series(
                user_id=user_id,
                currency=meta.currency,
                start_utc=start_utc,
                end_utc=end_utc,
                tz_name=meta.timezone,
                date_format="%Y-%m",
            )
        )
        by_cat = await self._build_category_items(
            user_id=user_id,
            currency=meta.currency,
            start_utc=start_utc,
            end_utc=end_utc,
            prev_start_utc=prev_start_utc,
            prev_end_utc=prev_end_utc,
            kind="expense",
        )
        acct_analytics = await self.get_accounts_analytics(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency=meta.currency,
        )

        pm_rows = await self._repo.aggregate_expense_payment_methods(
            user_id=user_id, currency=meta.currency, start_utc=start_utc, end_utc=end_utc
        )
        pm_total = sum(int(r["amount_minor"]) for r in pm_rows)
        by_pm = [
            PaymentMethodSlice(
                method=str(r["_id"]),
                amount_minor=int(r["amount_minor"]),
                transaction_count=int(r["tx_count"]),
                percent_of_total=_share_pct(int(r["amount_minor"]), pm_total),
            )
            for r in pm_rows
        ]

        merchant_rows = await self._repo.aggregate_expense_merchants(
            user_id=user_id, currency=meta.currency, start_utc=start_utc, end_utc=end_utc
        )
        by_merchant = [
            MerchantSpendItem(
                merchant=str(r["_id"]),
                amount_minor=int(r["amount_minor"]),
                transaction_count=int(r["tx_count"]),
            )
            for r in merchant_rows
        ]

        largest_docs = await self._repo.list_largest_expenses(
            user_id=user_id, currency=meta.currency, start_utc=start_utc, end_utc=end_utc
        )
        cat_map = await self._repo.lookup_categories_map(
            user_id=user_id,
            category_ids=[d["category_id"] for d in largest_docs if d.get("category_id")],
        )
        acct_map = await self._repo.lookup_accounts_map(
            user_id=user_id,
            account_ids=[d["account_id"] for d in largest_docs if d.get("account_id")],
        )
        largest = [
            TopTransactionRow(
                id=str(d["_id"]),
                title=str(d.get("title", "Expense")),
                amount_minor=int(d["amount_minor"]),
                category_name=str(cat_map[d["category_id"]].get("name", "Uncategorized"))
                if d.get("category_id") in cat_map
                else "Uncategorized",
                account_name=str(acct_map[d["account_id"]].get("name", "Account"))
                if d.get("account_id") in acct_map
                else "Account",
                occurred_at=d["occurred_at"],
            )
            for d in largest_docs
        ]

        days_span = max(1, (meta.end_date - meta.start_date).days + 1)
        months_span = max(1, len(series))
        return ExpenseAnalyticsResponse(
            period=meta,
            total_expenses_minor=totals["expense_minor"],
            average_daily_minor=int(totals["expense_minor"] // days_span),
            average_monthly_minor=int(totals["expense_minor"] // months_span),
            series=series,
            by_category=by_cat,
            by_account=acct_analytics.accounts,
            by_payment_method=by_pm,
            by_merchant=by_merchant,
            largest_expenses=largest,
        )

    async def get_cash_flow_analytics(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset = "last_6_months",
        start_date: date | None = None,
        end_date: date | None = None,
        currency: str | None = None,
    ) -> CashFlowAnalyticsResponse:
        meta, start_utc, end_utc, _, _ = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        totals = await self._repo.aggregate_period_totals(
            user_id=user_id, currency=meta.currency, start_utc=start_utc, end_utc=end_utc
        )
        monthly = self._to_series_points(
            await self._repo.aggregate_time_series(
                user_id=user_id,
                currency=meta.currency,
                start_utc=start_utc,
                end_utc=end_utc,
                tz_name=meta.timezone,
                date_format="%Y-%m",
            )
        )
        weekly = self._to_series_points(
            await self._repo.aggregate_time_series(
                user_id=user_id,
                currency=meta.currency,
                start_utc=start_utc,
                end_utc=end_utc,
                tz_name=meta.timezone,
                date_format="%G-W%V",
            )
        )
        inflows = totals["income_minor"]
        outflows = totals["expense_minor"]
        return CashFlowAnalyticsResponse(
            period=meta,
            cash_inflows_minor=inflows,
            cash_outflows_minor=outflows,
            net_cash_flow_minor=inflows - outflows,
            monthly_series=monthly,
            weekly_series=weekly,
        )

    async def get_savings_analytics(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset = "this_year",
        start_date: date | None = None,
        end_date: date | None = None,
        currency: str | None = None,
    ) -> SavingsAnalyticsResponse:
        meta, start_utc, end_utc, _, _ = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        totals = await self._repo.aggregate_period_totals(
            user_id=user_id, currency=meta.currency, start_utc=start_utc, end_utc=end_utc
        )
        series = self._to_series_points(
            await self._repo.aggregate_time_series(
                user_id=user_id,
                currency=meta.currency,
                start_utc=start_utc,
                end_utc=end_utc,
                tz_name=meta.timezone,
                date_format="%Y-%m",
            )
        )
        inc = totals["income_minor"]
        exp = totals["expense_minor"]
        net = inc - exp
        best = max(series, key=lambda s: s.net_minor) if series else None
        lowest = min(series, key=lambda s: s.net_minor) if series else None
        return SavingsAnalyticsResponse(
            period=meta,
            total_income_minor=inc,
            total_expenses_minor=exp,
            net_savings_minor=net,
            savings_rate_pct=_pct(net, inc),
            best_month=best,
            lowest_month=lowest,
            series=series,
            note=(
                "Accounting savings reflect eligible income minus eligible expenses "
                "(distinct from investment market returns)."
            ),
        )

    async def get_categories_analytics(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset = "this_month",
        start_date: date | None = None,
        end_date: date | None = None,
        currency: str | None = None,
    ) -> CategoriesAnalyticsResponse:
        meta, start_utc, end_utc, prev_start_utc, prev_end_utc = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        expense_cats = await self._build_category_items(
            user_id=user_id,
            currency=meta.currency,
            start_utc=start_utc,
            end_utc=end_utc,
            prev_start_utc=prev_start_utc,
            prev_end_utc=prev_end_utc,
            kind="expense",
        )
        income_cats = await self._build_category_items(
            user_id=user_id,
            currency=meta.currency,
            start_utc=start_utc,
            end_utc=end_utc,
            prev_start_utc=prev_start_utc,
            prev_end_utc=prev_end_utc,
            kind="income",
        )
        return CategoriesAnalyticsResponse(
            period=meta,
            expense_categories=expense_cats,
            income_categories=income_cats,
        )

    async def get_accounts_analytics(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset = "this_month",
        start_date: date | None = None,
        end_date: date | None = None,
        currency: str | None = None,
    ) -> AccountsAnalyticsResponse:
        meta, start_utc, end_utc, _, _ = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        summary = await self._account_service.get_summary(user_id)
        _, flows = await self._repo.aggregate_by_account(
            user_id=user_id,
            start_utc=start_utc,
            end_utc=end_utc,
            currency=currency,
        )
        acct_items: list[AccountAnalyticsItem] = []
        currencies_seen: set[str] = set()
        for acct in summary.accounts:
            if currency and acct.currency != currency.upper():
                continue
            currencies_seen.add(acct.currency)
            flow = flows.get(ObjectId(acct.id), {"credits": 0, "debits": 0, "tx_count": 0})
            acct_items.append(
                AccountAnalyticsItem(
                    account_id=acct.id,
                    account_name=acct.name,
                    account_type=acct.account_type,
                    is_liability=acct.is_liability,
                    currency=acct.currency,
                    minor_unit_exponent=acct.minor_unit_exponent,
                    current_balance_minor=acct.current_balance_minor,
                    outstanding_liability_minor=acct.outstanding_liability_minor,
                    credits_minor=flow["credits"],
                    debits_minor=flow["debits"],
                    net_cash_flow_minor=flow["credits"] - flow["debits"],
                    transaction_count=flow["tx_count"],
                )
            )

        return AccountsAnalyticsResponse(
            period=meta,
            total_assets_minor=summary.total_assets_minor,
            total_liabilities_minor=summary.total_liabilities_minor,
            net_worth_minor=summary.net_worth_minor,
            accounts=acct_items,
            multi_currency_accounts=len(currencies_seen) > 1,
        )

    async def get_budget_analytics(
        self,
        *,
        user_id: ObjectId,
        currency: str | None = None,
    ) -> BudgetAnalyticsResponse:
        return await self._budget_service.get_analytics(user_id=user_id, currency=currency)

    async def get_trends_analytics(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset = "last_6_months",
        granularity: TrendGranularity = "monthly",
        start_date: date | None = None,
        end_date: date | None = None,
        currency: str | None = None,
    ) -> TrendsAnalyticsResponse:
        meta, start_utc, end_utc, _, _ = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        fmt_map: dict[TrendGranularity, str] = {
            "daily": "%Y-%m-%d",
            "weekly": "%G-W%V",
            "monthly": "%Y-%m",
            "quarterly": "%Y-%m",
            "yearly": "%Y",
        }
        rows = await self._repo.aggregate_time_series(
            user_id=user_id,
            currency=meta.currency,
            start_utc=start_utc,
            end_utc=end_utc,
            tz_name=meta.timezone,
            date_format=fmt_map[granularity],
        )
        series = self._to_series_points(rows)
        if granularity == "quarterly" and series:
            q_map: dict[str, dict[str, int]] = {}
            for pt in series:
                year_s, month_s = pt.bucket.split("-")
                q_num = (int(month_s) - 1) // 3 + 1
                q_key = f"{year_s}-Q{q_num}"
                entry = q_map.setdefault(q_key, {"inc": 0, "exp": 0, "cnt": 0})
                entry["inc"] += pt.income_minor
                entry["exp"] += pt.expense_minor
                entry["cnt"] += pt.transaction_count
            series = [
                AnalyticsSeriesPoint(
                    bucket=k,
                    income_minor=v["inc"],
                    expense_minor=v["exp"],
                    net_minor=v["inc"] - v["exp"],
                    savings_rate_pct=_pct(v["inc"] - v["exp"], v["inc"]),
                    transaction_count=v["cnt"],
                )
                for k, v in sorted(q_map.items())
            ]

        signals: list[TrendSignal] = []
        if len(series) >= 2:
            prev_pt, curr_pt = series[-2], series[-1]
            if curr_pt.expense_minor > prev_pt.expense_minor:
                signals.append(
                    TrendSignal(
                        direction="increasing",
                        title=f"Spending increased in {curr_pt.bucket}",
                        detail=(
                            f"Expenses moved from {prev_pt.expense_minor} to "
                            f"{curr_pt.expense_minor} minor units vs {prev_pt.bucket}."
                        ),
                    )
                )
            elif curr_pt.expense_minor < prev_pt.expense_minor:
                signals.append(
                    TrendSignal(
                        direction="decreasing",
                        title=f"Spending decreased in {curr_pt.bucket}",
                        detail=(
                            f"Expenses declined from {prev_pt.expense_minor} to "
                            f"{curr_pt.expense_minor} minor units vs {prev_pt.bucket}."
                        ),
                    )
                )
            if len(series) >= 3:
                avg_exp = sum(p.expense_minor for p in series[:-1]) // (len(series) - 1)
                if avg_exp > 0 and curr_pt.expense_minor >= avg_exp * 2:
                    signals.append(
                        TrendSignal(
                            direction="unusual_spike",
                            title=f"Elevated spending signal in {curr_pt.bucket}",
                            detail=(
                                "Analytical signal: spending in this period is at least "
                                "2x the prior period average."
                            ),
                        )
                    )
        return TrendsAnalyticsResponse(
            period=meta,
            granularity=granularity,
            series=series,
            signals=signals,
        )

    async def get_period_comparison(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset = "this_month",
        start_date: date | None = None,
        end_date: date | None = None,
        compare_start_date: date | None = None,
        compare_end_date: date | None = None,
        currency: str | None = None,
    ) -> PeriodComparisonResponse:
        meta, start_utc, end_utc, prev_start_utc, prev_end_utc = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        if compare_start_date and compare_end_date:
            _, _, _, _, c_s, c_e = _resolve_analytics_window(
                preset="custom",
                start_date=compare_start_date,
                end_date=compare_end_date,
                tz_name=meta.timezone,
                week_starts_on="monday",
                now_utc=datetime.now(UTC),
            )
            c_start_utc, c_end_utc, _, _, _, _ = _resolve_analytics_window(
                preset="custom",
                start_date=c_s,
                end_date=c_e,
                tz_name=meta.timezone,
                week_starts_on="monday",
                now_utc=datetime.now(UTC),
            )
            prev_start_utc, prev_end_utc = c_start_utc, c_end_utc
            period_b_label = f"{c_s.isoformat()} to {c_e.isoformat()}"
        else:
            period_b_label = "Previous Equivalent Period"

        curr = await self._repo.aggregate_period_totals(
            user_id=user_id, currency=meta.currency, start_utc=start_utc, end_utc=end_utc
        )
        prev = await self._repo.aggregate_period_totals(
            user_id=user_id,
            currency=meta.currency,
            start_utc=prev_start_utc,
            end_utc=prev_end_utc,
        )

        def _metric(label: str, a: int, b: int) -> ComparisonMetric:
            diff = a - b
            return ComparisonMetric(
                label=label,
                period_a_minor=a,
                period_b_minor=b,
                absolute_diff_minor=diff,
                percent_diff=_change_pct(a, b),
                direction="up" if diff > 0 else ("down" if diff < 0 else "flat"),
            )

        metrics = [
            _metric("Income", curr["income_minor"], prev["income_minor"]),
            _metric("Expenses", curr["expense_minor"], prev["expense_minor"]),
            _metric(
                "Net Savings",
                curr["income_minor"] - curr["expense_minor"],
                prev["income_minor"] - prev["expense_minor"],
            ),
        ]
        cat_changes = await self._build_category_items(
            user_id=user_id,
            currency=meta.currency,
            start_utc=start_utc,
            end_utc=end_utc,
            prev_start_utc=prev_start_utc,
            prev_end_utc=prev_end_utc,
            kind="expense",
        )
        return PeriodComparisonResponse(
            currency=meta.currency,
            minor_unit_exponent=meta.minor_unit_exponent,
            period_a_label=f"{meta.start_date.isoformat()} to {meta.end_date.isoformat()}",
            period_b_label=period_b_label,
            metrics=metrics,
            category_changes=cat_changes,
        )

    async def get_insights(
        self,
        *,
        user_id: ObjectId,
        preset: AnalyticsDatePreset = "this_month",
        start_date: date | None = None,
        end_date: date | None = None,
        currency: str | None = None,
    ) -> InsightsAnalyticsResponse:
        meta, start_utc, end_utc, prev_start_utc, prev_end_utc = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        exp_cats = await self._build_category_items(
            user_id=user_id,
            currency=meta.currency,
            start_utc=start_utc,
            end_utc=end_utc,
            prev_start_utc=prev_start_utc,
            prev_end_utc=prev_end_utc,
            kind="expense",
        )
        inc_cats = await self._build_category_items(
            user_id=user_id,
            currency=meta.currency,
            start_utc=start_utc,
            end_utc=end_utc,
            prev_start_utc=prev_start_utc,
            prev_end_utc=prev_end_utc,
            kind="income",
        )
        insights: list[FinancialInsight] = []
        if inc_cats:
            top_inc = inc_cats[0]
            insights.append(
                FinancialInsight(
                    kind="income_source",
                    title=f"{top_inc.category_name} is your largest income source",
                    detail=(
                        f"Contributed {top_inc.percent_of_total:.1f}% of income during "
                        f"{meta.start_date} – {meta.end_date}."
                    ),
                )
            )
        for cat in exp_cats[:3]:
            if cat.change_pct is not None and cat.change_pct > 10:
                insights.append(
                    FinancialInsight(
                        kind="expense_change",
                        title=f"{cat.category_name} spending increased {cat.change_pct:.1f}%",
                        detail=(
                            f"Increased compared with the prior period "
                            f"({cat.previous_amount_minor} -> {cat.amount_minor} minor units)."
                        ),
                    )
                )
            elif cat.change_pct is not None and cat.change_pct < -10:
                insights.append(
                    FinancialInsight(
                        kind="expense_change",
                        title=f"{cat.category_name} spending decreased {abs(cat.change_pct):.1f}%",
                        detail=(
                            f"Decreased compared with the prior period "
                            f"({cat.previous_amount_minor} -> {cat.amount_minor} minor units)."
                        ),
                    )
                )
        if not insights:
            insights.append(
                FinancialInsight(
                    kind="insufficient_data",
                    title="Insufficient historical data for comparisons",
                    detail=(
                        "Record transactions across consecutive periods to generate "
                        "factual period-over-period observations."
                    ),
                )
            )
        return InsightsAnalyticsResponse(period=meta, insights=insights)

    async def get_report(
        self,
        *,
        user_id: ObjectId,
        report_type: ReportType = "expense",
        preset: AnalyticsDatePreset = "this_month",
        start_date: date | None = None,
        end_date: date | None = None,
        category_id: str | None = None,
        account_id: str | None = None,
        currency: str | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> FinancialReportResponse:
        meta, start_utc, end_utc, prev_start_utc, prev_end_utc = await self._resolve_context(
            user_id=user_id,
            preset=preset,
            start_date=start_date,
            end_date=end_date,
            currency_override=currency,
        )
        cat_oid = _parse_oid(category_id, "category_id")
        acct_oid = _parse_oid(account_id, "account_id")

        rows: list[ReportRow] = []
        total_primary = 0
        total_secondary = 0
        total_items = 0

        if report_type in {"income", "expense"}:
            tx_types = ["income"] if report_type == "income" else ["expense"]
            docs, total_items = await self._repo.list_report_transactions(
                user_id=user_id,
                currency=meta.currency,
                start_utc=start_utc,
                end_utc=end_utc,
                tx_types=tx_types,
                category_id=cat_oid,
                account_id=acct_oid,
                page=page,
                page_size=page_size,
            )
            cat_map = await self._repo.lookup_categories_map(
                user_id=user_id,
                category_ids=[d["category_id"] for d in docs if d.get("category_id")],
            )
            acct_map = await self._repo.lookup_accounts_map(
                user_id=user_id,
                account_ids=[d["account_id"] for d in docs if d.get("account_id")],
            )
            for d in docs:
                amt = int(d["amount_minor"])
                total_primary += amt
                c_name = (
                    str(cat_map[d["category_id"]].get("name", "Uncategorized"))
                    if d.get("category_id") in cat_map
                    else "Uncategorized"
                )
                a_name = (
                    str(acct_map[d["account_id"]].get("name", "Account"))
                    if d.get("account_id") in acct_map
                    else "Account"
                )
                rows.append(
                    ReportRow(
                        id=str(d["_id"]),
                        label=str(d.get("title", report_type.title())),
                        sublabel=f"{c_name} · {a_name}",
                        amount_minor=amt,
                        currency=meta.currency,
                        minor_unit_exponent=meta.minor_unit_exponent,
                        occurred_at=d["occurred_at"],
                    )
                )
        elif report_type == "category":
            cats = await self._build_category_items(
                user_id=user_id,
                currency=meta.currency,
                start_utc=start_utc,
                end_utc=end_utc,
                prev_start_utc=prev_start_utc,
                prev_end_utc=prev_end_utc,
                kind="expense",
                account_id=acct_oid,
            )
            total_items = len(cats)
            for c in cats:
                total_primary += c.amount_minor
                rows.append(
                    ReportRow(
                        id=c.category_id or "uncategorized",
                        label=c.category_name,
                        sublabel=f"{c.percent_of_total:.1f}% of expenses",
                        amount_minor=c.amount_minor,
                        secondary_amount_minor=c.previous_amount_minor,
                        count=c.transaction_count,
                        currency=meta.currency,
                        minor_unit_exponent=meta.minor_unit_exponent,
                    )
                )
        elif report_type == "account":
            acct_resp = await self.get_accounts_analytics(
                user_id=user_id,
                preset=preset,
                start_date=start_date,
                end_date=end_date,
                currency=meta.currency,
            )
            total_items = len(acct_resp.accounts)
            for a in acct_resp.accounts:
                total_primary += a.credits_minor
                total_secondary += a.debits_minor
                rows.append(
                    ReportRow(
                        id=a.account_id,
                        label=a.account_name,
                        sublabel=f"{a.account_type} · Balance {a.current_balance_minor}",
                        amount_minor=a.credits_minor,
                        secondary_amount_minor=a.debits_minor,
                        count=a.transaction_count,
                        currency=a.currency,
                        minor_unit_exponent=a.minor_unit_exponent,
                    )
                )
        elif report_type == "budget":
            b_resp = await self._budget_service.get_analytics(
                user_id=user_id, currency=meta.currency
            )
            total_items = len(b_resp.category_spending)
            for b in b_resp.category_spending:
                total_primary += b.budgeted_minor
                total_secondary += b.spent_minor
                rows.append(
                    ReportRow(
                        id=b.category_id or b.category_name,
                        label=b.category_name,
                        sublabel=f"{b.utilization_pct:.1f}% utilized",
                        amount_minor=b.budgeted_minor,
                        secondary_amount_minor=b.spent_minor,
                        currency=meta.currency,
                        minor_unit_exponent=meta.minor_unit_exponent,
                    )
                )
        else:  # cash_flow, monthly_summary, annual_summary
            fmt = "%Y" if report_type == "annual_summary" else "%Y-%m"
            pts = self._to_series_points(
                await self._repo.aggregate_time_series(
                    user_id=user_id,
                    currency=meta.currency,
                    start_utc=start_utc,
                    end_utc=end_utc,
                    tz_name=meta.timezone,
                    date_format=fmt,
                )
            )
            total_items = len(pts)
            for pt in pts:
                total_primary += pt.income_minor
                total_secondary += pt.expense_minor
                rows.append(
                    ReportRow(
                        id=pt.bucket,
                        label=pt.bucket,
                        sublabel=f"Net: {pt.net_minor}",
                        amount_minor=pt.income_minor,
                        secondary_amount_minor=pt.expense_minor,
                        count=pt.transaction_count,
                        currency=meta.currency,
                        minor_unit_exponent=meta.minor_unit_exponent,
                    )
                )

        total_pages = max(1, (total_items + page_size - 1) // page_size)
        return FinancialReportResponse(
            report_type=report_type,
            period=meta,
            total_primary_minor=total_primary,
            total_secondary_minor=total_secondary,
            rows=rows,
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
        )
