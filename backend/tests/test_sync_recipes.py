from unittest.mock import patch

import httpx
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Item, Category, Recipe, RecipeIngredient
from app.routers.crafting import Calculation, calculate
from app.schemas.rustwiki import RustWikiItem
from app.services.catalog import sync_catalog
from app.services.items import get_item_by_id
from app.services.recipes import get_recipe
from app.services.item_details import ensure_item_details
from scripts.sync_recipes import refresh, fetch_dataset


@pytest.fixture
def catalog():
    return [
        RustWikiItem(shortname="new.shirt", display_name="New shirt",
                     category="attire", is_craftable=True),
        RustWikiItem(shortname="cloth", display_name="Cloth",
                     category="resource", is_craftable=False),
    ]


@pytest.fixture
def db(catalog):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[
        Category.__table__, Item.__table__, Recipe.__table__, RecipeIngredient.__table__
    ])
    with Session(engine, autoflush=False) as session:
        sync_catalog(session, catalog)
        session.commit()
        yield session


def bundle(count=3):
    return {"new.shirt": {"craftable": True, "recipe": [
        {"shortname": "cloth", "quantity": count}
    ]}}


def test_new_recipe(db, catalog):
    assert refresh(db, catalog, bundle())["created"] == 1
    assert refresh(db, catalog, bundle())["unchanged"] == 1
    assert refresh(db, catalog, bundle(7))["updated"] == 1
    item_id = db.scalar(select(Recipe.item_id))
    assert get_item_by_id(db, item_id).has_recipe
    assert get_recipe(db, item_id).ingredients[0].quantity == 7
    data = Calculation(unit="batches", mode="recursive",
                       items=[{"item_id": item_id, "quantity": 2}])
    with patch("app.services.item_details.fetch_item_details") as fetch:
        assert calculate(data, db).totals[0].quantity == 14
        fetch.assert_not_called()


def test_incomplete(db, catalog):
    refresh(db, catalog, bundle())
    data = bundle()
    data["new.shirt"]["recipe"][0]["shortname"] = "not.loaded"
    for incomplete in [data, {}, {"new.shirt": {"craftable": True, "recipe": []}}]:
        assert refresh(db, catalog, incomplete)["pending"] == 1
        assert db.scalar(select(RecipeIngredient.quantity)) == 3


def test_removed(db, catalog):
    refresh(db, catalog, bundle())
    catalog[0].is_craftable = False
    refresh(db, catalog, {"new.shirt": {"craftable": False, "recipe": []}})
    assert db.scalar(select(Recipe.item_id)) is None


def test_offline(db, catalog):
    refresh(db, catalog, bundle())
    db.commit()
    item_id = db.scalar(select(Recipe.item_id))
    with patch("app.services.item_details.fetch_item_details",
               side_effect=httpx.TimeoutException("timeout")):
        assert ensure_item_details(db, item_id).id == item_id


def test_dataset():
    with patch("scripts.sync_recipes.httpx.get") as get:
        get.return_value.json.return_value = {"items": bundle(), "total": 1}
        assert fetch_dataset() == bundle()
        get.return_value.json.return_value["total"] = 2
        with pytest.raises(ValueError):
            fetch_dataset()


def test_new_category_auto_import(db, catalog):
    catalog[0].category = "new-category"
    catalog[0].shortname = "new.item"
    sync_catalog(db, catalog)
    db.flush()
    data = {"new.item": bundle()["new.shirt"]}
    stats = refresh(db, catalog, data)
    assert stats["created"] == stats["matched"] == 1
    assert stats["pending"] == stats["missing"] == 0
    assert refresh(db, catalog, data)["unchanged"] == 1


def test_bad_record_does_not_block_others(db, catalog):
    data = bundle()
    data["cloth"] = {"craftable": False, "recipe": None}
    data["unknown"] = data["new.shirt"]
    stats = refresh(db, catalog, data)
    assert stats["pending"] == 2
    assert stats["created"] == 1
