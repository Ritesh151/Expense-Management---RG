# Transactions & Advanced Filters API (Phase 10)

## Overview

Phase 10 provides a unified Transaction Management API over the shared `transactions` collection (`income`, `expense`, `transfer`, `refund`, `reversal`, `adjustment`), with server-side filtering, safe global search, stable sorting, saved filter presets, bulk operations, CSV export, and audit logging in `audit_logs`.

---

## Endpoints (`/api/v1/transactions`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/transactions` | Unified paginated, filterable, searchable, sortable transaction list + summary |
| `GET` | `/api/v1/transactions/search` | Dedicated search endpoint (`q` escaped with `re.escape`) |
| `GET` | `/api/v1/transactions/summary` | Filtered summary (`total_income_minor`, `total_expenses_minor`, `net_cash_flow_minor`, `total_transfers_minor`, `average_expense_minor`, `largest_expense_minor`, `largest_income_minor`) |
| `GET` | `/api/v1/transactions/{transaction_id}` | Detailed view + audit history + related transfer/refund/reversal record |
| `PATCH` | `/api/v1/transactions/{transaction_id}` | Edit permitted fields with ownership checks and audit trail |
| `POST` | `/api/v1/transactions/{transaction_id}/reverse` | Reverse a posted income/expense transaction with audit trail |
| `GET` | `/api/v1/transactions/saved-filters` | List user's private saved filters |
| `POST` | `/api/v1/transactions/saved-filters` | Create a saved filter (`409` on duplicate name) |
| `PATCH` | `/api/v1/transactions/saved-filters/{filter_id}` | Rename, update definition, or set default |
| `DELETE` | `/api/v1/transactions/saved-filters/{filter_id}` | Delete a saved filter |
| `POST` | `/api/v1/transactions/bulk-actions` | Perform `reassign_category`, `add_tags`, `archive`, `unarchive`, or `export` with per-item success/failure reporting |
| `POST` | `/api/v1/transactions/export` | Export filtered transactions as formula-sanitized CSV |

---

## Security & Precision Guarantees
- **Safe Search:** User search terms are escaped via `re.escape()` before regex matching; raw MongoDB operators from clients are never accepted.
- **Stable Sorting:** Every sort order (`newest`, `oldest`, `highest_amount`, `lowest_amount`, `title_asc`, `recently_updated`) includes `_id` as a deterministic tie-breaker.
- **Multi-Currency Safety:** Summary totals scope strictly to a single currency and emit `multi_currency_warning: true` when multiple currencies are present.
- **Auditability:** Edits, reversals, and bulk actions append immutable records to `audit_logs`.
