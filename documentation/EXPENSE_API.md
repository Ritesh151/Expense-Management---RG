# Expense Management API

All `/api/v1/expenses/*` endpoints require authentication (`get_current_auth`) and enforce strict `user_id` isolation.

## Endpoints
- `GET /api/v1/expenses/accounts`: Lists active user accounts (auto-seeds `Primary Account` if none exist).
- `GET /api/v1/expenses/categories` / `POST` / `PATCH /{id}` / `DELETE /{id}`: Manages expense categories (auto-seeds 25 default Essential, Lifestyle, Financial, and Other categories).
- `POST /api/v1/expenses` / `GET` / `GET /{id}` / `PATCH /{id}` / `DELETE /{id}`: Full expense CRUD using the shared `transactions` collection (`type="expense"`). Deletion performs an auditable soft-delete + reversal (`is_deleted=true`, `status="reversed"`).
- `GET /api/v1/expenses/summary` & `GET /api/v1/expenses/analytics`: Real MongoDB-backed totals, daily/weekly/monthly/yearly trends, category/account/payment-method distributions (netting refunds cleanly).
- `POST /api/v1/expenses/{id}/attachments` / `GET` / `GET /{att_id}/download` / `DELETE /{att_id}`: Private receipt upload/download/deletion validating magic-byte signatures for JPEG, PNG, WebP, and PDF (max 5 MB), stored outside public web roots.
- `POST /api/v1/expenses/recurring` / `GET` / `PATCH /{id}` / `DELETE /{id}`, `POST /recurring/{id}/occurrences/{occ_id}/pay`, `POST /recurring/{id}/occurrences/{occ_id}/skip`: Recurring expense lifecycle (`scheduled`, `due`, `paid`, `skipped`, `failed`). Due bills never affect balances until explicitly paid or auto-paid.
