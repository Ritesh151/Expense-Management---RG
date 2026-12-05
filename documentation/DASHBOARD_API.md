# Dashboard & Financial Analytics API

All dashboard endpoints require authentication (`get_current_auth`), enforce `user_id` isolation, and return `Cache-Control: private, no-store`.

## Endpoints (`/api/v1/dashboard`)
- `GET /summary`: Total balance (with opening balances), income, net expenses, net savings, savings rate, and previous-period comparisons.
- `GET /cash-flow`: Time-series income, expenses, and net cash flow grouped in the user's timezone.
- `GET /income-expenses`: Monthly income vs expense comparison series.
- `GET /spending-trends`: Daily/weekly/monthly expense trajectory.
- `GET /category-breakdown`: Category-wise net expense distribution with `Decimal` `ROUND_HALF_EVEN` percentages.
- `GET /recent-transactions`: Paginated, sortable transaction ledger for the selected period.
- `GET /budget-overview`: Monthly budget limits, spent amounts, remaining amounts, and utilization percentages.

## Financial Precision & Rules
- Monetary values are stored and aggregated as **64-bit integer minor units (`int64`)**.
- Internal transfers (`type="transfer"`) are excluded from income/expense totals and cancel out across net worth.
- Refunds (`type="income", is_refund=true`) reduce net expenses and category spending without inflating gross income.
- Reversed (`status="reversed"`) and soft-deleted (`is_deleted=true`) transactions are excluded from all calculations.
