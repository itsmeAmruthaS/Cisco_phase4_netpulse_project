import os
import subprocess
import sys

from sqlalchemy import create_engine, inspect


PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))


def _run_alembic(database_url: str, *arguments: str) -> str:
    environment = os.environ.copy()
    environment["DATABASE_URL"] = database_url
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *arguments],
        cwd=PROJECT_ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout + result.stderr


def test_location_migration_can_upgrade_downgrade_and_upgrade_again(tmp_path):
    database_path = tmp_path / "migrations.db"
    database_url = f"sqlite:///{database_path}"

    _run_alembic(database_url, "upgrade", "head")
    engine = create_engine(database_url)
    assert "location" in {column["name"] for column in inspect(engine).get_columns("devices")}

    history = _run_alembic(database_url, "current")
    assert "be342b67e4d3" in history

    _run_alembic(database_url, "downgrade", "-1")
    assert "location" not in {
        column["name"] for column in inspect(engine).get_columns("devices")
    }

    _run_alembic(database_url, "upgrade", "head")
    assert "location" in {column["name"] for column in inspect(engine).get_columns("devices")}
    engine.dispose()
