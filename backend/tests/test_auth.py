from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import ApiKey
from app.services.security import hash_api_key


client = TestClient(app)


@pytest.fixture
def mock_db():
    db = Mock()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        yield db
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_missing_api_key(mock_db):
    response = client.get("/categories")

    assert response.status_code == 401
    mock_db.scalar.assert_not_called()


def test_invalid_api_key(mock_db):
    mock_db.scalar.return_value = None

    response = client.get(
        "/categories",
        headers={"X-API-Key": "invalid-key"},
    )

    assert response.status_code == 401


def test_valid_api_key(mock_db):
    mock_db.scalar.return_value = ApiKey(
        id=1,
        label="Test",
        key_hash=hash_api_key("test-key"),
        is_active=True,
    )

    mock_db.scalars.return_value.all.return_value = []

    response = client.get(
        "/categories",
        headers={"X-API-Key": "test-key"},
    )

    assert response.status_code == 200
    assert response.json() == []
