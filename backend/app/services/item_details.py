from datetime import datetime, timedelta, timezone

import httpx

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Item, Recipe
from app.services.recipes import SUPPORTED_RECIPES, save_recipe
from app.services.rustwiki import fetch_item_details


CACHE_TTL = timedelta(hours=24)


def is_cache_valid(
    loaded_at: datetime | None,
) -> bool:

    if loaded_at is None:
        return False

    now = datetime.now(timezone.utc)

    return now - loaded_at < CACHE_TTL


def ensure_item_details(
    db: Session,
    item_id: int,
) -> Item:

    item = db.get(Item, item_id)

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Item not found",
        )

    if is_cache_valid(item.details_loaded_at):
        return item

    has_cache = item.details_loaded_at is not None

    try:
        data = fetch_item_details(item.shortname)

        item.description = data.item.description
        item.stack_size = data.item.stack_size
        item.workbench_tier = data.item.workbench_tier

        if (item.shortname in SUPPORTED_RECIPES and item.is_craftable
                and data.recipe and db.scalar(
                    select(Recipe.id).where(Recipe.item_id == item.id)
                ) is None):
            save_recipe(db, item, data.recipe)

        item.details_loaded_at = datetime.now(timezone.utc)

        db.commit()

    except (
        httpx.HTTPError,
        ValidationError,
        ValueError,
    ) as error:

        db.rollback()

        if has_cache or db.scalar(select(Recipe.id).where(Recipe.item_id == item_id)) is not None:
            return item

        raise HTTPException(
            status_code=503,
            detail="Item details are temporarily unavailable",
        ) from error

    return item
