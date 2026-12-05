import asyncio
import getpass
import os
import sys

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.logging import configure_logging
from app.database.connection import db_manager
from app.database.indexes import ensure_indexes
from app.repositories.auth_repository import AuthRepository
from app.services.owner_bootstrap import provision_initial_owner


async def _run_bootstrap() -> int:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)

    await db_manager.connect(settings)
    try:
        if not await db_manager.ping():
            print("ERROR: Unable to connect to MongoDB.", file=sys.stderr)
            return 1

        db = db_manager.get_database()
        await ensure_indexes(db)
        repo = AuthRepository(db)

        password = os.environ.get("INITIAL_OWNER_BOOTSTRAP_PASSWORD")
        if password is None and sys.stdin.isatty():
            password = getpass.getpass("Enter one-time bootstrap password for OWNER account: ")

        result = await provision_initial_owner(
            repo=repo,
            settings=settings,
            bootstrap_password=password,
        )
        print(f"Bootstrap status: created={result.created} email={result.email} ({result.reason})")
        return 0
    except AppException as exc:
        print(f"Bootstrap rejected [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    finally:
        await db_manager.close()


def main() -> None:
    raise SystemExit(asyncio.run(_run_bootstrap()))


if __name__ == "__main__":
    main()
