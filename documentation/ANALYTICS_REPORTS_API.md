# Advanced Analytics & Financial Reporting API (Phase 11)

## Overview

Phase 11 provides server-side MongoDB aggregation pipelines for financial analytics, period comparisons, factual insights, and reproducible financial reports.

---

## Endpoints (`/api/v1/analytics/*` & `/api/v1/reports`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/analytics/overview` | Income, expenses, net savings, savings rate, assets, liabilities, net worth, monthly averages |
| `GET` | `/api/v1/analytics/income` | Income trends, category distribution, account breakdown, highest period |
| `GET` | `/api/v1/analytics/expenses` | Expense trends, category/payment-method/merchant breakdowns, largest expenses |
| `GET` | `/api/v1/analytics/cash-flow` | Monthly & weekly inflows, outflows, and net cash flow (excluding transfers) |
| `GET` | `/api/v1/analytics/savings` | Savings rate, best/lowest month, zero-income safe handling (`savings_rate_pct: null`) |
| `GET` | `/api/v1/analytics/categories` | Income & expense category analytics including archived categories and prior-period deltas |
| `GET` | `/api/v1/analytics/accounts` | Account credits, debits, balances, and separate credit card liabilities |
| `GET` | `/api/v1/analytics/budgets` | Budget vs. actual performance and recommendations |
| `GET` | `/api/v1/analytics/trends` | Daily, weekly, monthly, quarterly, yearly trends + analytical signals |
| `GET` | `/api/v1/analytics/comparison` | Period A vs. Period B comparison with zero-denominator-safe percentage deltas |
| `GET` | `/api/v1/analytics/insights` | Data-backed observations or explicit `insufficient_data` notice |
| `GET` | `/api/v1/reports` | Paginated reproducible reports (`income`, `expense`, `cash_flow`, `category`, `account`, `budget`, `monthly_summary`, `annual_summary`) |

---

## Financial Calculation Rules
- Integer minor units + `Decimal` (`ROUND_HALF_UP`) for all percentages.
- Only `status == "posted"`, `is_deleted == False` transactions are aggregated.
- Transfers (`type == "transfer"`) are excluded from income and expenses.
- Refunds (`type == "income"` and `is_refund == True`) reduce net expenses.
- Currencies are never silently mixed across accounts or transactions.
