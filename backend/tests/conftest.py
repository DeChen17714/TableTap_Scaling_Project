"""Shared pytest fixtures for backend integration tests."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal, get_db
from app.main import app


@pytest.fixture()
def db_session() -> Generator:
    """Provide a database session for cleanup helpers."""

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def test_client() -> Generator[TestClient, None, None]:
    """Yield a FastAPI TestClient with the database dependency overridden."""

    def override_get_db():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.pop(get_db, None)
