import asyncio
import logging

from app.core.config import get_settings
from app.database.connection import db_manager
from app.repositories.expense_repository import ExpenseRepository
from app.repositories.income_repository import IncomeRepository
from app.repositories.recurring_repository import RecurringRepository
from app.services.expense_service import ExpenseService
from app.services.income_service import IncomeService
from app.services.recurring_service import RecurringService
from app.services.storage_service import PrivateStorageService

logger = logging.getLogger(__name__)


async def run_recurring_income_scheduler(
    stop_event: asyncio.Event,
    interval_seconds: int = 60,
) -> None:
    """Background loop that processes unified recurring rules, income, and expense schedules."""
    settings = get_settings()
    storage = PrivateStorageService(
        base_dir=settings.PRIVATE_UPLOAD_DIR,
        max_size_bytes=settings.MAX_ATTACHMENT_SIZE_BYTES,
    )

    while not stop_event.is_set():
        try:
            if await db_manager.ping():
                db = db_manager.get_database()

                recurring_service = RecurringService(RecurringRepository(db))
                auto_stats = await recurring_service.process_due_automations()
                if auto_stats["processed"] > 0 or auto_stats["failed"] > 0:
                    logger.info(
                        "Processed unified recurring automations: %s",
                        auto_stats,
                    )

                inc_service = IncomeService(IncomeRepository(db))
                inc_count = await inc_service.process_due_recurring_income()
                if inc_count > 0:
                    logger.info("Materialized %d recurring income transaction(s)", inc_count)

                exp_service = ExpenseService(ExpenseRepository(db), storage)
                due_count, paid_count = await exp_service.process_due_recurring_expenses()
                if due_count > 0 or paid_count > 0:
                    logger.info(
                        "Processed recurring expenses: due=%d auto_paid=%d",
                        due_count,
                        paid_count,
                    )
        except Exception:
            logger.exception("Error in recurring scheduler loop")

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval_seconds)
        except TimeoutError:
            continue
