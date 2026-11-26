"""Shared pytest fixtures.

By default every test runs against an isolated in-memory SQLite database with foreign keys
enabled, so tests never touch the developer's local ``ushurulens.db`` and can run
parallel-safe. The FastAPI app's ``get_db`` dependency is overridden to yield sessions bound
to that engine.

Set ``USHURULENS_TEST_DATABASE_URL`` to run the same suite against a real server (CI uses
this with PostgreSQL) so the primary database target is exercised, not just SQLite.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.core.config import settings
from app.core.security import login_rate_limiter
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.services import analysis_service, seed_service
from app.services.generator import GeneratorConfig

# Optional override: point the suite at a real server (e.g. PostgreSQL in CI).
TEST_DATABASE_URL = os.getenv("USHURULENS_TEST_DATABASE_URL")

# Small, fast but still realistically-shaped dataset for API tests.
TEST_CONFIG = GeneratorConfig(
    seed=7,
    business_count=40,
    transaction_count=800,
    window_months=6,
)


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> Iterator[None]:
    """Keep the process-wide login limiter from leaking between tests."""
    login_rate_limiter.clear()
    yield
    login_rate_limiter.clear()


@pytest.fixture()
def engine() -> Iterator[Engine]:
    if TEST_DATABASE_URL:
        eng = create_engine(TEST_DATABASE_URL, poolclass=StaticPool, future=True)
    else:
        eng = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )

        @event.listens_for(eng, "connect")
        def _fk_pragma(dbapi_connection, _record) -> None:  # noqa: ANN001
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    Base.metadata.create_all(eng)
    try:
        yield eng
    finally:
        Base.metadata.drop_all(eng)
        eng.dispose()


@pytest.fixture()
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        future=True,
    )


@pytest.fixture()
def db_session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    def _override_get_db() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    application = create_app()
    application.dependency_overrides[get_db] = _override_get_db
    with TestClient(application) as test_client:
        yield test_client
    application.dependency_overrides.clear()


@pytest.fixture()
def demo_users(session_factory: sessionmaker[Session]) -> None:
    session = session_factory()
    try:
        seed_service.ensure_demo_users(session)
        session.commit()
    finally:
        session.close()


@pytest.fixture()
def seeded(session_factory: sessionmaker[Session], demo_users: None):
    """A committed dataset (with analytics) that API tests can query."""
    session = session_factory()
    try:
        batch = seed_service.create_dataset(session, config=TEST_CONFIG)
        analysis_service.run_analysis(session, batch=batch)
        return batch
    finally:
        session.close()


def _login(client: TestClient, username: str, password: str) -> str:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture()
def admin_token(client: TestClient, demo_users: None) -> str:
    return _login(client, settings.demo_admin_username, settings.demo_admin_password)


@pytest.fixture()
def analyst_token(client: TestClient, demo_users: None) -> str:
    return _login(client, settings.demo_analyst_username, settings.demo_analyst_password)


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
