from collections.abc import Generator
import logging
from threading import Lock

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger("sales_intelligence.db")

_engine: Engine | None = None
_engine_lock = Lock()

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_engine() -> Engine:
    """Return the lazily initialized SQLAlchemy engine singleton."""
    global _engine

    if _engine is None:
        with _engine_lock:
            if _engine is None:
                if not settings.DATABASE_URL:
                    raise RuntimeError("DATABASE_URL is not configured.")

                engine = create_engine(
                    settings.DATABASE_URL,
                    pool_pre_ping=True,
                    pool_size=3,
                    max_overflow=2,
                    pool_recycle=1800,
                )
                SessionLocal.configure(bind=engine)
                _engine = engine

    return _engine


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it is always closed."""
    get_engine()
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> bool:
    """Verify database connectivity without logging credentials."""
    try:
        engine = get_engine()
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception as error:
        logger.warning(
            "Database connection check failed (%s).",
            type(error).__name__,
        )
        return False
