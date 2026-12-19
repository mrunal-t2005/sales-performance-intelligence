import importlib
import logging
from unittest.mock import MagicMock, patch

import pytest

from app.core.config import settings
from app.db import database

FAKE_DATABASE_URL = "postgresql+psycopg://fake_user:super_secret_pw@fake-host:5432/postgres"


@pytest.fixture(autouse=True)
def reset_database_state():
    original_engine = database._engine
    original_bind = database.SessionLocal.kw.get("bind")
    database._engine = None
    database.SessionLocal.configure(bind=None)
    yield
    database._engine = original_engine
    database.SessionLocal.configure(bind=original_bind)


def test_import_database_module_without_database_url(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", None)

    reloaded = importlib.reload(database)

    assert reloaded._engine is None
    assert reloaded.SessionLocal.kw.get("bind") is None


def test_session_local_defaults():
    assert database.SessionLocal.kw.get("autoflush") is False
    assert database.SessionLocal.kw.get("expire_on_commit") is False
    assert database.SessionLocal.kw.get("autocommit") is False


def test_get_engine_raises_when_database_url_missing(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", None)

    with pytest.raises(RuntimeError, match="DATABASE_URL is not configured."):
        database.get_engine()


def test_get_engine_initializes_lazily_with_expected_pool_settings(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", FAKE_DATABASE_URL)
    mock_engine = MagicMock()

    with patch("app.db.database.create_engine", return_value=mock_engine) as mock_create:
        first_engine = database.get_engine()
        second_engine = database.get_engine()

    mock_create.assert_called_once_with(
        FAKE_DATABASE_URL,
        pool_pre_ping=True,
        pool_size=3,
        max_overflow=2,
        pool_recycle=1800,
    )
    assert first_engine is mock_engine
    assert second_engine is mock_engine
    assert database.SessionLocal.kw.get("bind") is mock_engine


def test_get_db_yields_and_closes_session():
    mock_session = MagicMock()

    with (
        patch("app.db.database.get_engine") as mock_get_engine,
        patch("app.db.database.SessionLocal", return_value=mock_session) as mock_factory,
    ):
        generator = database.get_db()
        yielded = next(generator)

        assert yielded is mock_session
        mock_get_engine.assert_called_once()
        mock_factory.assert_called_once()
        mock_session.close.assert_not_called()

        with pytest.raises(StopIteration):
            next(generator)

    mock_session.close.assert_called_once()


def test_get_db_closes_session_on_exception():
    mock_session = MagicMock()

    with (
        patch("app.db.database.get_engine"),
        patch("app.db.database.SessionLocal", return_value=mock_session),
    ):
        generator = database.get_db()
        next(generator)

        with pytest.raises(ValueError, match="boom"):
            generator.throw(ValueError("boom"))

    mock_session.close.assert_called_once()


def test_check_database_connection_success():
    mock_connection = MagicMock()
    mock_engine = MagicMock()
    mock_engine.connect.return_value.__enter__.return_value = mock_connection

    with patch("app.db.database.get_engine", return_value=mock_engine):
        assert database.check_database_connection() is True

    mock_connection.execute.assert_called_once()
    executed_statement = mock_connection.execute.call_args.args[0]
    assert str(executed_statement) == "SELECT 1"


def test_check_database_connection_failure_logs_without_credentials(caplog):
    mock_engine = MagicMock()
    mock_engine.connect.side_effect = ConnectionError(
        f"Could not connect to {FAKE_DATABASE_URL}"
    )

    with (
        patch("app.db.database.get_engine", return_value=mock_engine),
        caplog.at_level(logging.WARNING, logger="sales_intelligence.db"),
    ):
        result = database.check_database_connection()

    assert result is False
    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert "ConnectionError" in message
    assert "super_secret_pw" not in message
    assert "fake_user" not in message
    assert "fake-host" not in message
    assert "postgresql+psycopg://" not in message
