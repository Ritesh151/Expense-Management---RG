# Budget Management API (Phase 9)

## Overview

Phase 9 delivers an authoritative, timezone-aware Budget Management System with real-time MongoDB tracking, idempotent threshold alerts, rollover policies, analytics, and data-driven recommendations.

---

## Tracking Engine & Rules

- **Formula:**
  - `effective_limit_minor = max(0, amount_minor + rollover_amount_minor)`
  - `remaining_minor = effective_limit_minor - spent_minor`
  - `utilization_pct = round((spent_minor / effective_limit_minor) * 100, 2)` via `Decimal` (`ROUND_HALF_UP`)
- **Eligible Transactions:**
  - Only `status == "posted"`, `is_deleted == False`, matching `currency`, within local calendar `[start_date, end_date]` converted to UTC half-open `[start_utc, end_utc)`.
  - `type == "expense"` adds to gross spending; `type == "income"` with `is_refund == True` reduces net spending.
  - Transfers (`type == "transfer"`), pending/scheduled entries, reversed entries, and transactions marked `exclude_from_budget` or `excluded_from_reports` are excluded.
- **No Duplicate Counting:** Each transaction is aggregated once per budget via MongoDB `$match` + `$group`.
- **Overlap Prevention:** Active budgets with the same `budget_type`, `currency`, overlapping date range, and intersecting `category_ids` return `409 Conflict`.

---

## Endpoints (`/api/v1/budgets`)

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/budgets` | Create budget (`201`); rejects archived categories (`400`) and overlapping active budgets (`409`) |
| `GET` | `/api/v1/budgets` | Paginated, filterable list (`status`, `budget_type`, `currency`, `q`) + dashboard totals |
| `GET` | `/api/v1/budgets/{budget_id}` | Single budget with live backend-computed tracking |
| `PATCH` | `/api/v1/budgets/{budget_id}` | Update budget fields, dates, categories, thresholds, or archive status |
| `DELETE` | `/api/v1/budgets/{budget_id}` | Archive if spending/alerts exist; soft-delete if unused |
| `POST` | `/api/v1/budgets/{budget_id}/duplicate` | Duplicate to next period with optional explicit rollover (`none`, `carry_unused`, `carry_all`) |
| `GET` | `/api/v1/budgets/{budget_id}/summary` | Budget tracking + eligible transactions + category breakdown + alert history |
| `GET` | `/api/v1/budgets/analytics` | Monthly budget vs actual performance, category distribution, and data-driven observations |
| `GET` | `/api/v1/budgets/categories` | Aggregated category-wise budget limits and utilization |
| `GET` | `/api/v1/budgets/alerts` | List budget alerts (`?unread_only=true\|false`) |
| `POST` | `/api/v1/budgets/alerts/{alert_id}/read` | Mark an alert as read |
| `GET` | `/api/v1/budgets/settings` | Get user budget preferences |
| `PATCH` | `/api/v1/budgets/settings` | Update default currency, thresholds, notification preference, rollover policy, week start, and timezone |
