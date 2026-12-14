"""VPS catalog refresh. Run from backend with python -m scripts.sync_recipes."""
import argparse
from collections import Counter

import httpx
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.database import SessionLocal
from app.models import Item, Recipe, RecipeIngredient
from app.services.catalog import sync_catalog
from app.services.rustwiki import BASE_URL, fetch_all_items


class Part(BaseModel):
    shortname: str = Field(min_length=1)
    quantity: int = Field(strict=True, gt=0, le=2147483647)


class Entry(BaseModel):
    craftable: bool = Field(strict=True)
    recipe: list[Part]


def fetch_dataset():
    response = httpx.get(
        BASE_URL + "calculators/craft",
        headers={"X-API-Key": settings.rust_wiki_api_key},
        timeout=45,
    )
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("items"), dict):
        raise ValueError("Unexpected dataset format")
    if not data["items"] or len(data["items"]) != data.get("total"):
        raise ValueError("Incomplete dataset")
    return data["items"]


def refresh(db, catalog, dataset):
    stats = Counter()
    items = {item.shortname: item for item in db.scalars(select(Item))}
    recipes = {row.item_id: row for row in db.scalars(select(Recipe))}
    current = {}
    for row in db.scalars(select(RecipeIngredient)):
        current.setdefault(row.recipe_id, {})[row.ingredient_item_id] = row.quantity
    names = {row.shortname for row in catalog}
    stats["craftable"] = sum(row.is_craftable for row in catalog)
    stats["pending"] = 0

    def pending(name, reason):
        stats["pending"] += 1
        print(f"Pending {name!r}: {reason}")

    for name in sorted(dataset.keys() - names):
        raw = dataset[name]
        if isinstance(raw, dict) and (raw.get("recipe") or raw.get("craftable")):
            pending(name, "not present in catalog")

    for row in catalog:
        item = items[row.shortname]
        old = recipes.get(item.id)
        if row.shortname not in dataset:
            if row.is_craftable or old:
                pending(row.shortname, "missing from dataset")
            continue
        try:
            entry = Entry.model_validate(dataset[row.shortname])
        except ValidationError:
            pending(row.shortname, "invalid recipe format")
            continue
        if entry.craftable != row.is_craftable or bool(entry.recipe) != entry.craftable:
            pending(row.shortname, "inconsistent flags or empty recipe")
            continue
        if not entry.craftable:
            if old:
                db.delete(old)
                stats["removed"] += 1
            continue
        if any(part.shortname not in names for part in entry.recipe):
            pending(row.shortname, "unknown ingredient")
            continue
        quantities = Counter()
        for part in entry.recipe:
            quantities[items[part.shortname].id] += part.quantity
        if max(quantities.values()) > 2147483647:
            pending(row.shortname, "quantity exceeds database limit")
            continue
        if old and current.get(old.id) == quantities:
            stats["unchanged"] += 1
            continue
        if old:
            db.execute(delete(RecipeIngredient).where(RecipeIngredient.recipe_id == old.id))
            stats["updated"] += 1
        else:
            old = Recipe(item_id=item.id, output_quantity=None)
            db.add(old)
            db.flush()
            stats["created"] += 1
        for key, count in quantities.items():
            db.add(RecipeIngredient(recipe_id=old.id, ingredient_item_id=key, quantity=count))
    db.flush()
    stats["matched"] = stats["created"] + stats["updated"] + stats["unchanged"]
    stats["missing"] = stats["craftable"] - stats["matched"]
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    catalog = fetch_all_items()
    with SessionLocal() as db:
        counts = sync_catalog(db, catalog)
        db.flush()
        if not args.dry_run:
            db.commit()
        print("Catalog:", counts)
        dataset = fetch_dataset()
        stats = refresh(db, catalog, dataset)
        if args.dry_run:
            db.rollback()
            print("Preview only")
        else:
            db.commit()
        print("Recipes:", dict(stats))
        if stats["pending"]:
            print("Incomplete entries kept for next scheduled refresh.")


if __name__ == "__main__":
    try:
        main()
    except httpx.HTTPStatusError as exc:
        raise SystemExit(f"Rust Wiki HTTP {exc.response.status_code}") from None
    except (ValueError, httpx.RequestError, SQLAlchemyError) as exc:
        raise SystemExit(f"Sync failed: {type(exc).__name__}") from None
