from math import ceil

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Category, Item, Recipe
from app.services.recipes import SUPPORTED_RECIPES
from app.schemas.item import ItemDetails, ItemPage, ItemSummary


def get_items(
    db: Session,
    page: int,
    limit: int,
    q: str | None = None,
    category: str | None = None,
    is_craftable: bool | None = None,
) -> ItemPage:

    filters = []

    if q and q.strip():
        search = q.strip()

        filters.append(
            or_(
                Item.display_name.icontains(
                    search,
                    autoescape=True,
                ),
                Item.shortname.icontains(
                    search,
                    autoescape=True,
                ),
            )
        )

    if category and category.strip():
        filters.append(
            Category.slug == category.strip().lower()
        )

    if is_craftable is not None:
        filters.append(
            Item.is_craftable.is_(is_craftable)
        )

    count_statement = (
        select(func.count(Item.id))
        .join(Category, Item.category_id == Category.id)
        .where(*filters)
    )

    total = db.scalar(count_statement) or 0

    statement = (
        select(
            Item.id,
            Item.shortname,
            Item.display_name,
            Category.slug.label("category"),
            Item.icon_url,
            Item.is_craftable,
        )
        .join(Category, Item.category_id == Category.id)
        .where(*filters)
        .order_by(Item.display_name, Item.id)
        .offset((page - 1) * limit)
        .limit(limit)
    )

    rows = db.execute(statement).mappings().all()

    return ItemPage(
        page=page,
        limit=limit,
        total=total,
        pages=ceil(total / limit),
        results=[
            ItemSummary.model_validate(row)
            for row in rows
        ],
    )


def get_item_by_id(
    db: Session,
    item_id: int,
) -> ItemDetails | None:

    statement = (
        select(
            Item.id,
            Item.shortname,
            Item.display_name,
            Category.slug.label("category"),
            Item.icon_url,
            Item.is_craftable,
            Item.description,
            Item.stack_size,
            Item.workbench_tier,
            Item.acquisition,
            Item.details_loaded_at,
        )
        .join(Category, Item.category_id == Category.id)
        .where(Item.id == item_id)
    )

    row = db.execute(statement).mappings().one_or_none()

    if row is None:
        return None

    row = dict(row)
    row["has_recipe"] = ((row["is_craftable"] and row["shortname"] in SUPPORTED_RECIPES) or
                         db.scalar(select(Recipe.id).where(Recipe.item_id == item_id)) is not None)
    return ItemDetails.model_validate(row)
