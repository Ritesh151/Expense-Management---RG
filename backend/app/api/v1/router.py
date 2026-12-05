from fastapi import APIRouter

from app.api.v1.routers import (
    accounts,
    analytics,
    auth,
    budgets,
    categories,
    dashboard,
    expenses,
    income,
    recurring,
    sessions,
    transactions,
    users,
)

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(sessions.router)
api_v1_router.include_router(dashboard.router)
api_v1_router.include_router(income.router)
api_v1_router.include_router(expenses.router)
api_v1_router.include_router(accounts.router)
api_v1_router.include_router(categories.router)
api_v1_router.include_router(budgets.router)
api_v1_router.include_router(transactions.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(recurring.router)


@api_v1_router.get("/info", tags=["System"])
async def api_v1_info() -> dict[str, object]:
    """Return API v1 metadata."""
    return {
        "success": True,
        "data": {
            "version": "v1",
            "status": "ready",
        },
        "error": None,
    }
