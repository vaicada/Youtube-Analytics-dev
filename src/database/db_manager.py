"""Database manager — session factory and context manager.

Provides:
- DatabaseManager: configures engine + sessionmaker from URL or config
- session(): context manager that auto-commits or rolls back on error

Usage:
    from src.database.db_manager import DatabaseManager

    db = DatabaseManager(url="sqlite:///data/music_analytics.db")
    with db.session() as session:
        session.add(Video(...))
    # auto-committed on exit, rolled back on exception
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from src.database.models import Base

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages database engine and provides session context managers.

    Args:
        url: SQLAlchemy database URL.
             e.g. "sqlite:///data/music_analytics.db"
                  "sqlite:///:memory:" (for testing)
        echo: If True, SQLAlchemy logs all SQL statements (debug mode).
    """

    def __init__(self, url: str, echo: bool = False) -> None:
        self._engine = create_engine(url, echo=echo)
        self._session_factory = sessionmaker(bind=self._engine, expire_on_commit=False)
        logger.debug("DatabaseManager initialized: url=%s", url)

    def create_tables(self) -> None:
        """Create all tables defined in Base.metadata if they don't exist."""
        Base.metadata.create_all(self._engine)
        logger.info("Database tables created/verified")

    def drop_tables(self) -> None:
        """Drop all tables. Use only in tests or during reset."""
        Base.metadata.drop_all(self._engine)
        logger.warning("All database tables dropped")

    @contextmanager
    def session(self) -> Generator[Session, None, None]:
        """Provide a transactional session scope.

        Commits on successful exit, rolls back on any exception.
        Always closes the session.

        Example:
            with db.session() as s:
                s.add(video)
            # committed here

            with db.session() as s:
                raise ValueError("oops")
            # rolled back here
        """
        sess = self._session_factory()
        try:
            yield sess
            sess.commit()
            logger.debug("Session committed successfully")
        except Exception:
            sess.rollback()
            logger.debug("Session rolled back due to exception")
            raise
        finally:
            sess.close()

    def health_check(self) -> bool:
        """Return True if the database connection is healthy."""
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.error("Database health check failed: %s", e)
            return False

    @property
    def session_factory(self) -> sessionmaker:
        """Expose session factory for use by repositories."""
        return self._session_factory
