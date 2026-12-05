import logging
from typing import Any

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.core.config import Settings

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages the PyMongo AsyncMongoClient lifecycle and database access."""

    def __init__(self) -> None:
        self._client: AsyncMongoClient[dict[str, Any]] | None = None
        self._database_name: str = ""

    async def connect(self, settings: Settings) -> None:
        """Initialize AsyncMongoClient with configured timeouts."""
        if self._client is not None:
            return

        self._database_name = settings.MONGODB_DATABASE
        self._client = AsyncMongoClient(
            settings.MONGODB_URI,
            connectTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
            serverSelectionTimeoutMS=settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
        )
        logger.info("Initialized MongoDB AsyncMongoClient for database '%s'", self._database_name)

    async def close(self) -> None:
        """Close the MongoDB client connection cleanly."""
        if self._client is not None:
            await self._client.close()
            self._client = None
            logger.info("Closed MongoDB AsyncMongoClient")

    def get_database(self) -> AsyncDatabase[dict[str, Any]]:
        """Return the configured application AsyncDatabase."""
        if self._client is None:
            raise RuntimeError("Database client is not initialized")
        return self._client[self._database_name]

    async def ping(self) -> bool:
        """Verify MongoDB connectivity via an actual ping command."""
        if self._client is None:
            return False
        try:
            db = self.get_database()
            result = await db.command("ping")
            return float(result.get("ok", 0.0)) == 1.0
        except PyMongoError:
            logger.warning("MongoDB ping failed", exc_info=True)
            return False


db_manager = DatabaseManager()
