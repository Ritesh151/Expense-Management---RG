# Authentication & Security Guide

## Roles
- **`OWNER`**: Assigned exclusively via the trusted backend bootstrap CLI (`python -m app.cli.bootstrap_owner`) using `INITIAL_ADMIN_EMAIL`.
- **`ADMIN`**: Assigned only by authorized backend administrative actions.
- **`USER`**: Default role for all public registrations. Users cannot self-assign or modify roles.

## Initial Owner Provisioning
```bash
cd backend
# Interactive prompt (recommended; password is never echoed or logged):
python -m app.cli.bootstrap_owner
```
- Idempotent: If the `INITIAL_ADMIN_EMAIL` account already exists, existing passwords and security settings are preserved and no duplicate is created.
- Every execution records an `audit_logs` entry.

## Session & Token Architecture
- **Password Hashing:** Argon2id (`argon2-cffi`).
- **Access Tokens:** Short-lived JWT (`15m`), stored in `HttpOnly`, `SameSite=Lax` cookies.
- **Refresh Tokens:** Opaque 256-bit tokens (`7d`), SHA-256 hashed in MongoDB `sessions` with `family_id` rotation. Reuse of a revoked token revokes the entire token family.
- **CSRF Protection:** Double-submit `csrf_token` cookie + `X-CSRF-Token` header on authenticated state-changing requests.
- **No Browser Token Storage:** Tokens are never stored in `localStorage` or `sessionStorage`.
