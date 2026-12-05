import logging
from dataclasses import dataclass

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.security import UserRole, hash_password, validate_password_strength
from app.repositories.auth_repository import AuthRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BootstrapResult:
    """Outcome of the idempotent initial owner provisioning process."""

    created: bool
    email: str
    reason: str


async def provision_initial_owner(
    *,
    repo: AuthRepository,
    settings: Settings,
    bootstrap_password: str | None,
    full_name: str = "System Owner",
) -> BootstrapResult:
    """
    Idempotently provision the initial OWNER account from INITIAL_ADMIN_EMAIL.
    Never overwrites an existing account's password or security settings,
    never uses a default password, and never logs credentials.
    """
    if not settings.INITIAL_ADMIN_ENABLED:
        raise AppException(
            code="BOOTSTRAP_DISABLED",
            message="Initial admin provisioning is disabled (INITIAL_ADMIN_ENABLED=false)",
        )

    if not settings.INITIAL_ADMIN_EMAIL:
        raise AppException(
            code="BOOTSTRAP_EMAIL_MISSING",
            message="INITIAL_ADMIN_EMAIL is not configured",
        )

    owner_email = str(settings.INITIAL_ADMIN_EMAIL)
    existing = await repo.find_user_by_email(owner_email)
    if existing is not None:
        await repo.record_audit_log(
            user_id=existing["_id"],
            action="owner_bootstrap_skipped_existing",
            metadata={"role": str(existing.get("role", ""))},
        )
        logger.info("Initial owner provisioning skipped: account already exists")
        return BootstrapResult(
            created=False,
            email=owner_email,
            reason="Owner account already exists; existing credentials and settings preserved",
        )

    if not bootstrap_password:
        raise AppException(
            code="BOOTSTRAP_PASSWORD_REQUIRED",
            message="A strong one-time bootstrap password must be provided",
        )

    validate_password_strength(bootstrap_password)
    password_hash = hash_password(bootstrap_password)

    owner_doc = await repo.create_user(
        full_name=full_name,
        email=owner_email,
        password_hash=password_hash,
        role=UserRole.OWNER,
        email_verified=True,
    )
    await repo.record_audit_log(
        user_id=owner_doc["_id"],
        action="owner_bootstrap_created",
        metadata={"role": UserRole.OWNER.value},
    )
    logger.info("Initial owner account provisioned successfully")
    return BootstrapResult(
        created=True,
        email=owner_email,
        reason="Initial OWNER account created and verified",
    )
