from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from bson import ObjectId
from fastapi import Depends, Request, status

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.security import UserRole, decode_access_token
from app.database.connection import db_manager
from app.repositories.account_repository import AccountRepository
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.auth_repository import AuthRepository
from app.repositories.budget_repository import BudgetRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.dashboard_repository import DashboardRepository
from app.repositories.expense_repository import ExpenseRepository
from app.repositories.income_repository import IncomeRepository
from app.repositories.recurring_repository import RecurringRepository
from app.repositories.transaction_repository import TransactionRepository
from app.services.account_service import AccountService
from app.services.analytics_service import AnalyticsService
from app.services.auth_service import AuthService
from app.services.budget_service import BudgetService
from app.services.category_service import CategoryService
from app.services.dashboard_service import DashboardService
from app.services.email_service import EmailService
from app.services.expense_service import ExpenseService
from app.services.income_service import IncomeService
from app.services.recurring_service import RecurringService
from app.services.storage_service import PrivateStorageService
from app.services.transaction_service import TransactionService


@dataclass(frozen=True)
class AuthenticatedContext:
    user_doc: dict[str, Any]
    user_id: ObjectId
    role: UserRole
    session_id: str


def get_auth_repository() -> AuthRepository:
    return AuthRepository(db_manager.get_database())


def get_auth_service(
    repo: AuthRepository = Depends(get_auth_repository),
    settings: Settings = Depends(get_settings),
) -> AuthService:
    return AuthService(repo=repo, email_service=EmailService(settings), settings=settings)


def get_dashboard_repository() -> DashboardRepository:
    return DashboardRepository(db_manager.get_database())


def get_dashboard_service(
    repo: DashboardRepository = Depends(get_dashboard_repository),
) -> DashboardService:
    return DashboardService(repo=repo)


def get_income_repository() -> IncomeRepository:
    return IncomeRepository(db_manager.get_database())


def get_income_service(
    repo: IncomeRepository = Depends(get_income_repository),
) -> IncomeService:
    return IncomeService(repo=repo)


def get_expense_repository() -> ExpenseRepository:
    return ExpenseRepository(db_manager.get_database())


def get_storage_service(
    settings: Settings = Depends(get_settings),
) -> PrivateStorageService:
    return PrivateStorageService(
        base_dir=settings.PRIVATE_UPLOAD_DIR,
        max_size_bytes=settings.MAX_ATTACHMENT_SIZE_BYTES,
    )


def get_expense_service(
    repo: ExpenseRepository = Depends(get_expense_repository),
    storage: PrivateStorageService = Depends(get_storage_service),
) -> ExpenseService:
    return ExpenseService(repo=repo, storage=storage)


def get_account_repository() -> AccountRepository:
    return AccountRepository(db_manager.get_database())


def get_account_service(
    repo: AccountRepository = Depends(get_account_repository),
) -> AccountService:
    return AccountService(repo=repo)


def get_category_repository() -> CategoryRepository:
    return CategoryRepository(db_manager.get_database())


def get_category_service(
    repo: CategoryRepository = Depends(get_category_repository),
) -> CategoryService:
    return CategoryService(repo=repo)


def get_budget_repository() -> BudgetRepository:
    return BudgetRepository(db_manager.get_database())


def get_budget_service(
    repo: BudgetRepository = Depends(get_budget_repository),
) -> BudgetService:
    return BudgetService(repo=repo)


def get_transaction_repository() -> TransactionRepository:
    return TransactionRepository(db_manager.get_database())


def get_transaction_service(
    repo: TransactionRepository = Depends(get_transaction_repository),
) -> TransactionService:
    return TransactionService(repo=repo)


def get_analytics_repository() -> AnalyticsRepository:
    return AnalyticsRepository(db_manager.get_database())


def get_analytics_service(
    repo: AnalyticsRepository = Depends(get_analytics_repository),
    account_service: AccountService = Depends(get_account_service),
    budget_service: BudgetService = Depends(get_budget_service),
) -> AnalyticsService:
    return AnalyticsService(
        repo=repo, account_service=account_service, budget_service=budget_service
    )


def get_recurring_repository() -> RecurringRepository:
    return RecurringRepository(db_manager.get_database())


def get_recurring_service(
    repo: RecurringRepository = Depends(get_recurring_repository),
) -> RecurringService:
    return RecurringService(repo=repo)


def _extract_access_token(request: Request) -> str | None:
    cookie_token = request.cookies.get("access_token")
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    return None


async def get_current_auth(
    request: Request,
    repo: AuthRepository = Depends(get_auth_repository),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedContext:
    raw_token = _extract_access_token(request)
    if not raw_token:
        raise AppException(
            code="UNAUTHENTICATED",
            message="Authentication required",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    payload = decode_access_token(raw_token, settings)
    user_id_str = str(payload["sub"])
    session_id_str = str(payload["sid"])

    if not ObjectId.is_valid(user_id_str) or not ObjectId.is_valid(session_id_str):
        raise AppException(
            code="INVALID_TOKEN",
            message="Invalid authentication token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user_id = ObjectId(user_id_str)
    session_id = ObjectId(session_id_str)

    active_session = await repo.find_active_session_by_id(
        session_id=session_id,
        user_id=user_id,
    )
    if active_session is None:
        raise AppException(
            code="SESSION_REVOKED",
            message="Session is no longer active",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user_doc = await repo.find_user_by_id(user_id)
    if user_doc is None or not bool(user_doc.get("is_active", True)):
        raise AppException(
            code="USER_UNAVAILABLE",
            message="User account is unavailable",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    return AuthenticatedContext(
        user_doc=user_doc,
        user_id=user_id,
        role=UserRole(str(user_doc["role"])),
        session_id=session_id_str,
    )


def require_roles(
    *allowed_roles: UserRole,
) -> Callable[[AuthenticatedContext], AuthenticatedContext]:
    """Enforce role-based authorization on protected endpoints."""

    def _dependency(
        auth: AuthenticatedContext = Depends(get_current_auth),
    ) -> AuthenticatedContext:
        if auth.role not in allowed_roles:
            raise AppException(
                code="FORBIDDEN",
                message="Insufficient permissions for this action",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return auth

    return _dependency
