from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.dependencies.auth import get_current_api_key
from app.main import app
from app.models import ApiKey


client = TestClient(app)


@pytest.fixture
def mock_db():
    db = Mock()

    def override_get_db():
        yield db

    def override_auth():
        return ApiKey(
            id=1,
            label="Test",
            key_hash="test",
            is_active=True,
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_api_key] = override_auth

    try:
        yield db
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_api_key, None)


def test_items_require_api_key():
    response = client.get("/items")

    assert response.status_code == 401


def test_empty_catalog(mock_db):
    mock_db.scalar.return_value = 0
    mock_db.execute.return_value.mappings.return_value.all.return_value = []

    response = client.get("/items")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 0
    assert data["pages"] == 0
    assert data["results"] == []


def test_invalid_page(mock_db):
    response = client.get("/items?page=0")

    assert response.status_code == 422


def test_invalid_limit(mock_db):
    response = client.get("/items?limit=500")

    assert response.status_code == 422


def test_item_not_found(mock_db):
    result = mock_db.execute.return_value.mappings.return_value
    result.one_or_none.return_value = None

    response = client.get("/items/99999999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Item not found"
