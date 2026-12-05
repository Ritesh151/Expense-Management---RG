# Accounts & Categories Management API (Phase 8)

## Overview

Phase 8 implements production-ready account management, atomic account-to-account transfers, credit card liability & available-credit tracking, net worth calculation, and unified income/expense category management with safe archival and transaction reassignment.

---

## Account Types & Balance Rules

Supported `account_type` values:
- **Assets:** `cash`, `savings`, `current`, `bank`, `digital_wallet`, `investment`, `other` (plus legacy `checking`)
- **Liabilities:** `credit_card`

### Integer Minor-Unit Balance Formula
All amounts are stored as integer minor units (`amount_minor`, `opening_balance_minor`, `credit_limit_minor`). No floating-point math is used.

- **Current Balance (`current_balance_minor`):**
  `opening_balance_minor + total_credits_minor - total_debits_minor`
  where:
  - `credits` = posted `income` + posted `transfer` (`transfer_direction = "in"`)
  - `debits` = posted `expense` + posted `transfer` (`transfer_direction = "out"`)
- **Credit Card Liability (`is_liability = true`):**
  - `outstanding_liability_minor = max(0, -current_balance_minor)`
  - `available_credit_minor = credit_limit_minor - outstanding_liability_minor`
- **Net Worth (`AccountSummaryResponse`):**
  For active accounts with `include_in_net_worth = true`:
  - Asset accounts contribute `current_balance_minor` to `total_assets_minor` (negative overdrafts add to `total_liabilities_minor`)
  - Liability accounts contribute `outstanding_liability_minor` to `total_liabilities_minor`
  - `net_worth_minor = total_assets_minor - total_liabilities_minor`

### Security & Privacy
- Account numbers/nicknames are masked on input via `_mask_account_number` (`****1234`); raw numbers are never persisted.
- All Pydantic models use `extra="forbid"`, rejecting unknown/sensitive fields such as `pin` or `cvv` with `422`.
- Every endpoint scopes queries by `user_id` from the authenticated JWT context.

---

## Accounts & Transfers Endpoints (`/api/v1/accounts`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/accounts/summary` | Net worth, total assets, total liabilities, active count, accounts, and recent transfers |
| `POST` | `/api/v1/accounts` | Create a new account (`201`) |
| `GET` | `/api/v1/accounts` | List accounts (`?include_archived=false`) |
| `GET` | `/api/v1/accounts/{account_id}` | Get account details and live balance |
| `PATCH` | `/api/v1/accounts/{account_id}` | Update account metadata, credit card settings, or archive status |
| `DELETE` | `/api/v1/accounts/{account_id}` | Hard-delete if unused; safely archive if transactions or transfers exist |
| `GET` | `/api/v1/accounts/{account_id}/transactions` | Paginated, searchable, filterable account ledger (`q`, `type`, `start_date`, `end_date`, `sort_order`, `page`, `page_size`) |
| `POST` | `/api/v1/accounts/transfers` | Create an atomic transfer with paired `out`/`in` transaction legs (`201`) |
| `GET` | `/api/v1/accounts/transfers` | List user transfers |
| `GET` | `/api/v1/accounts/transfers/{transfer_id}` | Get single transfer |
| `POST` | `/api/v1/accounts/transfers/{transfer_id}/reverse` | Post offsetting reversal legs and mark transfer `reversed` |

### Transfer Behavior
- **Idempotency:** Supplying `idempotency_key` deduplicates retries via unique index `uniq_transfer_idempotency`.
- **Cross-Currency Transfers:** When source and destination currencies differ, `exchange_rate` (`Decimal > 0`) is required and converted using `Decimal` with `ROUND_HALF_EVEN`.

---

## Categories Endpoints (`/api/v1/categories`)

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/categories` | Create an `income` or `expense` category (`409` on duplicate name+type per user) |
| `GET` | `/api/v1/categories` | List categories (`?type=income\|expense&include_archived=true`) with `transaction_count` |
| `GET` | `/api/v1/categories/{category_id}` | Get single category |
| `PATCH` | `/api/v1/categories/{category_id}` | Update name, description, icon, color, or `is_active` |
| `DELETE` | `/api/v1/categories/{category_id}` | Delete unused category, or archive/reassign (`?reassign_to_category_id=...`) when transactions exist |
| `GET` | `/api/v1/categories/{category_id}/transactions` | Paginated transactions belonging to the category |
