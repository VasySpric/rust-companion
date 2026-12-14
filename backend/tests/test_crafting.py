from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers import crafting
from app.schemas.recipe import IngredientResponse, RecipeResponse

client = TestClient(app)
url = "/crafting/calculate"
row = {"item_id": 1, "quantity": 5}


@pytest.fixture
def recipes(monkeypatch):
    db = Mock()
    db.scalars.return_value.all.return_value = []
    db.get.side_effect = lambda _, i: SimpleNamespace(
        id=i, icon_url=None, shortname={1: "chair", 2: "table"}.get(i, "wood"), display_name=str(i)
    )
    data = {i: RecipeResponse(item_id=i, output_quantity=2, ingredients=[
        IngredientResponse(id=10, shortname="board", display_name="Board",
                           icon_url=None, quantity=3)
    ]) for i in (1, 2)}
    db.execute.return_value.scalars.return_value.all.side_effect = lambda: list(data)
    monkeypatch.setattr(crafting, "get_recipe", lambda db, i: data.get(i))
    monkeypatch.setitem(app.dependency_overrides, crafting.get_db, lambda: db)
    monkeypatch.setitem(app.dependency_overrides, crafting.get_current_api_key, lambda: True)
    return data


def test_auth():
    assert client.post(url, json={"items": [row]}).status_code == 401


def test_rounding(recipes):
    result = client.post(url, json={"items": [row]}).json()
    assert result["totals"][0]["quantity"] == 9
    assert result["batches"][0]["surplus"] == 1
    assert result["batches"][0]["batches"] == 3


def test_group_before_rounding(recipes):
    rows = [row, row, dict(row, item_id=2)]
    result = client.post(url, json={"items": rows}).json()
    assert len(result["totals"]) == 1
    assert result["totals"][0]["quantity"] == 24


def test_unknown_output(recipes):
    recipes[1].output_quantity = None
    result = client.post(url, json={"items": [row]}).json()
    assert result["estimated"] == ["1"]
    assert result["totals"][0]["quantity"] == 15
    result = client.post(url, json={"items": [row], "unit": "batches"}).json()
    assert result["totals"][0]["quantity"] == 15
    assert result["batches"][0]["surplus"] is None


@pytest.mark.parametrize("quantity", [0, -1, 100001, True, 1.2, "2"])
def test_invalid(recipes, quantity):
    assert client.post(url, json={"items": [dict(row, quantity=quantity)]}).status_code == 422


def test_no_partial_results(recipes):
    for i, expected in [(3, 422), (2, 409)]:
        recipes[2].ingredients = []
        response = client.post(url, json={"items": [row, dict(row, item_id=i)]})
        assert response.status_code == expected
        assert "totals" not in response.json()


def part(i, name, quantity):
    return IngredientResponse(id=i, shortname=name, display_name=name,
                              icon_url=None, quantity=quantity)


def recursive(items, unit="batches"):
    return client.post(url, json={"mode": "recursive", "items": items, "unit": unit})


def test_shared_branch(recipes):
    recipes[10] = RecipeResponse(item_id=10, output_quantity=4,
                                 ingredients=[part(20, "wood", 2)])
    items = [row, dict(row, item_id=2)]
    result = recursive(items).json()
    # 15 + 15 boards require 8 batches, each costing 2 wood.
    assert result["totals"] == [part(20, "wood", 16).model_dump()]
    assert result["batches"][-1]["surplus"] == 2
    assert len(result["nodes"]) == 3
    assert result["roots"] == [1, 2]
    assert result["nodes"][0]["ingredients"][0]["quantity"] == 15
    # 3 + 3 boards need 2 batches. 1 + 1 need only one.
    for i in (1, 2):
        recipes[i].ingredients = [part(10, "board", 1)]
    assert recursive([dict(r, quantity=1) for r in items]).json()["totals"][0]["quantity"] == 2


def test_nested_root(recipes):
    recipes[1].ingredients = [part(2, "table", 1)]
    items = [dict(row, item_id=2), row]
    assert recursive(items).json()["totals"][0]["quantity"] == 24
    assert recursive(items, "items").json()["totals"][0]["quantity"] == 12


def test_cycle(recipes):
    recipes[1].ingredients = [part(2, "table", 1)]
    recipes[2].ingredients = [part(1, "chair", 1)]
    response = recursive([row])
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "cycle"


def test_depth(recipes, monkeypatch):
    monkeypatch.setattr(crafting, "MAX_DEPTH", 1)
    recipes[1].ingredients = [part(2, "table", 1)]
    assert recursive([dict(row, item_id=2), row]).json()["detail"]["code"] == "depth"


def test_child_yield(recipes):
    recipes[1].ingredients = [part(2, "table", 1)]
    recipes[2].output_quantity = None
    result = recursive([row]).json()
    assert result["estimated"] == ["2"]
    assert result["totals"][0]["quantity"] == 15


def test_boundary(recipes):
    result = recursive([row]).json()
    assert len(result["nodes"]) == 1
    assert result["totals"][0]["quantity"] == 15


@pytest.mark.parametrize("name, quantity, expected, surplus", [
    ("gears", 1, {3: 225, 4: 5, 5: 100}, 0),
    ("lowgradefuel", 10, {3: 18, 4: 10, 5: 9}, 2),
])
def test_three_inputs_and_nested_recipe(recipes, name, quantity, expected, surplus):
    db = app.dependency_overrides[crafting.get_db]()
    db.get.side_effect = lambda _, i: SimpleNamespace(
        id=i, icon_url=None, shortname=name if i == 2 else "root", display_name=str(i)
    )
    gear = name == "gears"
    recipes[1].ingredients = [part(2, name, quantity),
                              part(3, "shared", 200 if gear else 15),
                              part(4, "other", 5 if gear else 10)]
    recipes[2].output_quantity = None
    recipes[2].ingredients = [part(3, "shared", 25 if gear else 1),
                              part(5, "extra", 100 if gear else 3)]
    result = recursive([dict(row, quantity=1)]).json()
    assert result["estimated"] == []
    assert [len(n["ingredients"]) for n in result["nodes"]] == [3, 2]
    assert result["batches"][-1]["surplus"] == surplus
    assert {m["id"]: m["quantity"] for m in result["totals"]} == expected


def test_missing_recipe_flag(recipes):
    db = app.dependency_overrides[crafting.get_db]()
    db.scalars.return_value.all.return_value = [10]
    assert recursive([row]).json()["unresolved"] == [10]


def test_chairs_and_tables(recipes):
    for recipe in recipes.values():
        recipe.output_quantity = None
    response = client.post(url, json={"items": [
        {"item_id": 1, "quantity": 10}, {"item_id": 2, "quantity": 2}
    ]})
    assert response.status_code == 200
    data = response.json()
    assert data["roots"] == [1, 2]
    assert len(data["nodes"]) == 2
    assert set(data["estimated"]) == {"1", "2"}
    assert data["totals"][0]["quantity"] == 36


def test_recursive_by_default(recipes):
    recipes[1].ingredients = [part(2, "table", 1)]
    result = client.post(url, json={"items": [row]}).json()
    assert len(result["nodes"]) == 2
    assert result["totals"][0]["quantity"] == 6
