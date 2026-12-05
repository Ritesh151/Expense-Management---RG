import logging
from typing import Any

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.asynchronous.database import AsyncDatabase

logger = logging.getLogger(__name__)


async def ensure_indexes(database: AsyncDatabase[dict[str, Any]]) -> None:
    """Ensure all MongoDB collection indexes for authentication and security."""
    await database["users"].create_indexes(
        [
            IndexModel(
                [("email_normalized", ASCENDING)], unique=True, name="uniq_email_normalized"
            ),
            IndexModel([("role", ASCENDING)], name="idx_users_role"),
            IndexModel([("created_at", DESCENDING)], name="idx_users_created_at"),
        ]
    )

    await database["sessions"].create_indexes(
        [
            IndexModel([("token_hash", ASCENDING)], unique=True, name="uniq_session_token_hash"),
            IndexModel(
                [("user_id", ASCENDING), ("revoked_at", ASCENDING)], name="idx_sessions_user"
            ),
            IndexModel([("family_id", ASCENDING)], name="idx_sessions_family"),
            IndexModel(
                [("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_sessions_expires"
            ),
        ]
    )

    await database["email_verification_tokens"].create_indexes(
        [
            IndexModel([("token_hash", ASCENDING)], unique=True, name="uniq_email_verify_hash"),
            IndexModel([("user_id", ASCENDING)], name="idx_email_verify_user"),
            IndexModel(
                [("expires_at", ASCENDING)],
                expireAfterSeconds=0,
                name="ttl_email_verify_expires",
            ),
        ]
    )

    await database["password_reset_tokens"].create_indexes(
        [
            IndexModel([("token_hash", ASCENDING)], unique=True, name="uniq_pw_reset_hash"),
            IndexModel([("user_id", ASCENDING)], name="idx_pw_reset_user"),
            IndexModel(
                [("expires_at", ASCENDING)],
                expireAfterSeconds=0,
                name="ttl_pw_reset_expires",
            ),
        ]
    )

    await database["audit_logs"].create_indexes(
        [
            IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_audit_user"),
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("resource_id", ASCENDING),
                    ("created_at", DESCENDING),
                ],
                name="idx_audit_user_resource",
            ),
            IndexModel(
                [("action", ASCENDING), ("created_at", DESCENDING)], name="idx_audit_action"
            ),
        ]
    )

    await database["user_settings"].create_indexes(
        [
            IndexModel([("user_id", ASCENDING)], unique=True, name="uniq_user_settings_user"),
        ]
    )

    await database["accounts"].create_indexes(
        [
            IndexModel(
                [("user_id", ASCENDING), ("is_deleted", ASCENDING), ("is_archived", ASCENDING)],
                name="idx_accounts_user_active",
            ),
        ]
    )

    await database["categories"].create_indexes(
        [
            IndexModel(
                [("user_id", ASCENDING), ("is_deleted", ASCENDING), ("type", ASCENDING)],
                name="idx_categories_user_type",
            ),
        ]
    )

    await database["transactions"].create_indexes(
        [
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("is_deleted", ASCENDING),
                    ("status", ASCENDING),
                    ("occurred_at", DESCENDING),
                ],
                name="idx_tx_user_status_date",
            ),
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("is_deleted", ASCENDING),
                    ("status", ASCENDING),
                    ("type", ASCENDING),
                    ("occurred_at", DESCENDING),
                ],
                name="idx_tx_user_status_type_date",
            ),
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("is_deleted", ASCENDING),
                    ("status", ASCENDING),
                    ("category_id", ASCENDING),
                    ("occurred_at", DESCENDING),
                ],
                name="idx_tx_user_status_cat_date",
            ),
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("is_deleted", ASCENDING),
                    ("status", ASCENDING),
                    ("account_id", ASCENDING),
                    ("occurred_at", DESCENDING),
                ],
                name="idx_tx_user_status_acct_date",
            ),
            IndexModel(
                [("recurring_source_id", ASCENDING), ("scheduled_for_utc", ASCENDING)],
                unique=True,
                partialFilterExpression={
                    "recurring_source_id": {"$type": "objectId"},
                    "is_deleted": False,
                },
                name="uniq_tx_recurring_occurrence",
            ),
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("is_deleted", ASCENDING),
                    ("merchant", ASCENDING),
                    ("occurred_at", DESCENDING),
                ],
                name="idx_tx_user_merchant_date",
            ),
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("is_deleted", ASCENDING),
                    ("amount_minor", ASCENDING),
                    ("_id", ASCENDING),
                ],
                name="idx_tx_user_amount",
            ),
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("is_deleted", ASCENDING),
                    ("updated_at", DESCENDING),
                    ("_id", DESCENDING),
                ],
                name="idx_tx_user_updated",
            ),
        ]
    )

    await database["recurring_transactions"].create_indexes(
        [
            IndexModel(
                [
                    ("is_active", ASCENDING),
                    ("is_deleted", ASCENDING),
                    ("next_occurrence", ASCENDING),
                ],
                name="idx_recurring_due",
            ),
            IndexModel(
                [("user_id", ASCENDING), ("is_deleted", ASCENDING), ("type", ASCENDING)],
                name="idx_recurring_user_type",
            ),
        ]
    )

    await database["recurring_occurrences"].create_indexes(
        [
            IndexModel(
                [("recurring_id", ASCENDING), ("scheduled_for_utc", ASCENDING)],
                unique=True,
                name="uniq_recurring_occurrence_slot",
            ),
            IndexModel(
                [("user_id", ASCENDING), ("status", ASCENDING), ("scheduled_for_utc", DESCENDING)],
                name="idx_occurrence_user_status",
            ),
        ]
    )

    await database["transfers"].create_indexes(
        [
            IndexModel(
                [("user_id", ASCENDING), ("occurred_at", DESCENDING)],
                name="idx_transfers_user_date",
            ),
            IndexModel(
                [("user_id", ASCENDING), ("idempotency_key", ASCENDING)],
                unique=True,
                partialFilterExpression={"idempotency_key": {"$type": "string"}},
                name="uniq_transfer_idempotency",
            ),
        ]
    )

    await database["budgets"].create_indexes(
        [
            IndexModel(
                [("user_id", ASCENDING), ("is_deleted", ASCENDING), ("month", ASCENDING)],
                name="idx_budgets_user_month",
            ),
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("is_deleted", ASCENDING),
                    ("status", ASCENDING),
                    ("start_date", ASCENDING),
                    ("end_date", ASCENDING),
                ],
                name="idx_budgets_user_status_dates",
            ),
            IndexModel(
                [("user_id", ASCENDING), ("is_deleted", ASCENDING), ("budget_type", ASCENDING)],
                name="idx_budgets_user_type",
            ),
        ]
    )

    await database["budget_alerts"].create_indexes(
        [
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("budget_id", ASCENDING),
                    ("period_key", ASCENDING),
                    ("threshold_pct", ASCENDING),
                    ("alert_type", ASCENDING),
                ],
                unique=True,
                name="uniq_budget_alert_once",
            ),
            IndexModel(
                [("user_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)],
                name="idx_budget_alerts_user_created",
            ),
        ]
    )

    await database["saved_filters"].create_indexes(
        [
            IndexModel(
                [("user_id", ASCENDING), ("name_normalized", ASCENDING)],
                unique=True,
                name="uniq_saved_filter_user_name",
            ),
        ]
    )

    await database["automation_jobs"].create_indexes(
        [
            IndexModel(
                [("status", ASCENDING), ("scheduled_for_utc", ASCENDING)],
                name="idx_automation_jobs_status_sched",
            ),
            IndexModel(
                [("recurring_id", ASCENDING), ("scheduled_for_utc", ASCENDING)],
                unique=True,
                name="uniq_automation_job_slot",
            ),
        ]
    )

    await database["notification_events"].create_indexes(
        [
            IndexModel(
                [("user_id", ASCENDING), ("created_at", DESCENDING)],
                name="idx_notification_events_user_date",
            ),
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("recurring_id", ASCENDING),
                    ("scheduled_for_utc", ASCENDING),
                    ("event_type", ASCENDING),
                ],
                unique=True,
                name="uniq_notification_event_once",
            ),
        ]
    )

    logger.info("Ensured MongoDB authentication, security, and financial indexes")
