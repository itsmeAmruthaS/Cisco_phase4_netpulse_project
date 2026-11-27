import importlib
from unittest.mock import Mock

from sqlalchemy.engine import make_url

from app import config
from app.db import session


def test_database_url_is_built_from_mysql_environment(monkeypatch):
    monkeypatch.setenv("MYSQL_HOST", "db.example")
    monkeypatch.setenv("MYSQL_PORT", "3307")
    monkeypatch.setenv("MYSQL_DATABASE", "devices")
    monkeypatch.setenv("MYSQL_USER", "netpulse user")
    monkeypatch.setenv("MYSQL_PASSWORD", "p@ss/word")
    monkeypatch.setenv("DATABASE_URL", "")

    try:
        reloaded_config = importlib.reload(config)
        parsed_url = make_url(reloaded_config.DATABASE_URL)

        assert parsed_url.drivername == "mysql+pymysql"
        assert parsed_url.host == "db.example"
        assert parsed_url.port == 3307
        assert parsed_url.database == "devices"
        assert parsed_url.username == "netpulse user"
        assert parsed_url.password == "p@ss/word"
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_database_url_environment_value_takes_precedence(monkeypatch):
    expected_url = "mysql+pymysql://user:pass@db.example:3308/devices"
    monkeypatch.setenv("MYSQL_HOST", "ignored.example")
    monkeypatch.setenv("DATABASE_URL", expected_url)

    try:
        reloaded_config = importlib.reload(config)
        assert reloaded_config.DATABASE_URL == expected_url
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_get_db_closes_session_after_use(monkeypatch):
    db = Mock()
    monkeypatch.setattr(session, "SessionLocal", Mock(return_value=db))

    dependency = session.get_db()
    assert next(dependency) is db
    dependency.close()

    db.close.assert_called_once_with()
