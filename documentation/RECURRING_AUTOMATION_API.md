# Recurring Transactions & Automation Engine API (Phase 12)

## Overview

Phase 12 implements a unified, idempotent Recurring Transactions & Automation Engine covering recurring income and expenses, flexible frequencies (`daily`, `weekly`, `biweekly`, `monthly`, `quarterly`, `half_yearly`, `yearly`, `custom`), month-end/leap-year clamping, three automation modes (`reminder_only`, `scheduled_draft`, `auto_post`), atomic worker job claiming, calendar projections, and financial forecasting.

---

## Endpoints (`/api/v1/recurring`)

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/recurring` | Create a recurring income or expense schedule (`201`) |
| `GET` | `/api/v1/recurring` | Dashboard summary + list of recurring rules & recent occurrences |
| `GET` | `/api/v1/recurring/{recurring_id}` | Get schedule details |
| `PATCH` | `/api/v1/recurring/{recurring_id}` | Update future occurrence rules (never alters posted history) |
| `DELETE` | `/api/v1/recurring/{recurring_id}` | Cancel & soft-delete schedule |
| `POST` | `/api/v1/recurring/{recurring_id}/pause` | Pause schedule |
| `POST` | `/api/v1/recurring/{recurring_id}/resume` | Resume schedule |
| `POST` | `/api/v1/recurring/{recurring_id}/skip-next` | Mark next occurrence `skipped` and advance `next_occurrence` |
| `GET` | `/api/v1/recurring/{recurring_id}/history` | Execution history for a single schedule |
| `GET` | `/api/v1/recurring/calendar` | Recorded + projected occurrences in `[start_date, end_date]` |
| `GET` | `/api/v1/recurring/forecast` | Estimated upcoming income, expenses, and net cash flow |
| `GET` | `/api/v1/recurring/occurrences` | All executed occurrences across schedules |

---

## Automation & Idempotency Guarantees
- **Atomic Job Claiming:** `claim_due_rule` uses `find_one_and_update` with `processing_lock_until` so concurrent workers cannot execute the same due rule simultaneously, and expired locks recover automatically after restarts.
- **Duplicate Prevention:** Unique indexes `uniq_recurring_occurrence_slot` (`recurring_id`, `scheduled_for_utc`), `uniq_tx_recurring_occurrence` (`recurring_source_id`, `scheduled_for_utc`), and `uniq_notification_event_once` guarantee zero duplicate transactions or alerts.
- **Month-End Policy:** Monthly/quarterly/half-yearly/yearly rules clamp `anchor_day` to `min(anchor_day, monthrange(year, month)[1])` (e.g., Jan 31 -> Feb 28/29 -> Mar 31).
