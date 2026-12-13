import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.dependencies.auth import get_current_api_key
from app.main import app
from app.models import ApiKey, Category, Item, ListItem


@pytest.fixture
def list_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)

    with Session(engine, expire_on_commit=False) as db:
        key = ApiKey(
            label="Test user",
            key_hash="a" * 64,
            is_active=True,
        )

        category = Category(
            slug="general",
            name="General",
        )

        db.add_all([key, category])
        db.flush()

        item = Item(
            shortname="box.wooden.large",
            display_name="Large Wood Box",
            category_id=category.id,
            is_craftable=True,
        )

        db.add(item)
        db.commit()

        def override_db():
            yield db

        def override_auth():
            return key

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_current_api_key] = override_auth

        try:
            with TestClient(app) as client:
                yield client, db, item.id
        finally:
            app.dependency_overrides.pop(get_db, None)
            app.dependency_overrides.pop(
                get_current_api_key,
                None,
            )

    engine.dispose()


def test_create_list(list_client):
    client, _, _ = list_client

    response = client.post(
        "/lists",
        json={"name": "Storage"},
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Storage"


def test_get_lists(list_client):
    client, _, _ = list_client

    client.post("/lists", json={"name": "Storage"})

    response = client.get("/lists")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_rename_list(list_client):
    client, _, _ = list_client

    result = client.post(
        "/lists",
        json={"name": "Storage"},
    )

    list_id = result.json()["id"]

    response = client.patch(
        f"/lists/{list_id}",
        json={"name": "Main base"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Main base"


def test_list_item_crud(list_client):
    client, _, item_id = list_client

    result = client.post(
        "/lists",
        json={"name": "Storage"},
    )

    list_id = result.json()["id"]

    response = client.post(
        f"/lists/{list_id}/items",
        json={"item_id": item_id, "quantity": 5},
    )

    assert response.status_code == 201

    response = client.get(f"/lists/{list_id}")

    assert response.json()["items"][0]["quantity"] == 5

    response = client.patch(
        f"/lists/{list_id}/items/{item_id}",
        json={"quantity": 10},
    )

    assert response.status_code == 200
    assert response.json()["quantity"] == 10

    response = client.delete(
        f"/lists/{list_id}/items/{item_id}"
    )

    assert response.status_code == 204

    response = client.get(f"/lists/{list_id}")

    assert response.json()["items"] == []


def test_duplicate_item(list_client):
    client, _, item_id = list_client

    result = client.post(
        "/lists",
        json={"name": "Storage"},
    )

    list_id = result.json()["id"]

    data = {"item_id": item_id, "quantity": 2}

    client.post(f"/lists/{list_id}/items", json=data)

    response = client.post(
        f"/lists/{list_id}/items",
        json=data,
    )

    assert response.status_code == 409


def test_invalid_quantity(list_client):
    client, _, item_id = list_client

    response = client.post(
        "/lists/1/items",
        json={"item_id": item_id, "quantity": 0},
    )

    assert response.status_code == 422


def test_delete_list(list_client):
    client, db, item_id = list_client

    result = client.post(
        "/lists",
        json={"name": "Storage"},
    )

    list_id = result.json()["id"]

    client.post(
        f"/lists/{list_id}/items",
        json={"item_id": item_id, "quantity": 3},
    )

    response = client.delete(f"/lists/{list_id}")

    assert response.status_code == 204

    response = client.get(f"/lists/{list_id}")

    assert response.status_code == 404

    db.expire_all()

    assert db.get(ListItem, (list_id, item_id)) is None


def test_list_owner_isolation(list_client):
    client, db, _ = list_client

    result = client.post(
        "/lists",
        json={"name": "Private list"},
    )

    list_id = result.json()["id"]

    second_key = ApiKey(
        label="Second user",
        key_hash="b" * 64,
        is_active=True,
    )

    db.add(second_key)
    db.commit()

    app.dependency_overrides[get_current_api_key] = (
        lambda: second_key
    )

    assert client.get("/lists").json() == []

    assert client.get(
        f"/lists/{list_id}"
    ).status_code == 404

    assert client.delete(
        f"/lists/{list_id}"
    ).status_code == 404
