import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from psycopg import Connection
from psycopg_pool import ConnectionPool

from app.core.config import get_settings
from app.main import app

TEST_ENV_FILE = Path(__file__).resolve().parents[1] / ".env.test"


def _load_test_env(path: Path) -> None:
    if not path.exists():
        raise RuntimeError(
            f"Missing {path}. Create backend/.env.test for your Neon test branch"
        )

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        key, sep, value = line.partition("=")
        if not sep:
            continue

        os.environ[key.strip()] = value.strip().strip('"').strip("'")


@pytest.fixture(scope="session", autouse=True)
def test_env() -> None:
    _load_test_env(TEST_ENV_FILE)
    get_settings.cache_clear()

    settings = get_settings()
    if settings.app_env != "test":
        raise RuntimeError(
            f"Refusing to run test with APP_ENV={settings.app_env!r}; expected 'test'"
        )


@pytest.fixture(scope="session")
def session_client(test_env: None) -> Iterator[TestClient]:
    with TestClient(app) as client:
        yield client


@pytest.fixture
def client(session_client: TestClient) -> Iterator[TestClient]:
    session_client.cookies.clear()

    pool = cast(ConnectionPool, app.state.db_pool)
    with pool.connection() as conn, conn.transaction():
        conn.execute("TRUNCATE TABLE users CASCADE")

    yield session_client


@pytest.fixture
def db_conn(client: TestClient) -> Iterator[Connection[Any]]:
    pool = cast(ConnectionPool, app.state.db_pool)
    with pool.connection() as conn:
        yield conn
