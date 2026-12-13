from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Item, Recipe, RecipeIngredient
from app.schemas.recipe import (
    IngredientResponse,
    ItemUsageResponse,
    RecipeResponse,
)
from app.schemas.rustwiki import RustWikiIngredient


SUPPORTED_RECIPES = {
    "box.wooden.large",
    "box.wooden",
    "chair",
    "table",
}


def save_recipe(
    db: Session,
    item: Item,
    ingredients: list[RustWikiIngredient],
) -> None:

    if item.shortname not in SUPPORTED_RECIPES:
        return

    recipe = db.scalar(
        select(Recipe).where(
            Recipe.item_id == item.id
        )
    )

    if not ingredients:
        if recipe is not None:
            db.delete(recipe)

        return

    shortnames = [
        ingredient.shortname
        for ingredient in ingredients
    ]

    ingredient_items = db.scalars(
        select(Item).where(
            Item.shortname.in_(shortnames)
        )
    ).all()

    item_map = {
        ingredient.shortname: ingredient
        for ingredient in ingredient_items
    }

    missing = set(shortnames) - set(item_map)

    if missing:
        raise ValueError("Unknown recipe ingredients")

    if recipe is None:
        recipe = Recipe(
            item_id=item.id,
            output_quantity=None,
        )

        db.add(recipe)
        db.flush()

    db.execute(
        delete(RecipeIngredient).where(
            RecipeIngredient.recipe_id == recipe.id
        )
    )

    quantities = {}

    for ingredient in ingredients:
        ingredient_id = item_map[ingredient.shortname].id

        quantities[ingredient_id] = (
            quantities.get(ingredient_id, 0)
            + ingredient.quantity
        )

    for ingredient_id, quantity in quantities.items():
        db.add(
            RecipeIngredient(
                recipe_id=recipe.id,
                ingredient_item_id=ingredient_id,
                quantity=quantity,
            )
        )


def get_recipe(
    db: Session,
    item_id: int,
) -> RecipeResponse | None:

    recipe = db.scalar(
        select(Recipe).where(
            Recipe.item_id == item_id
        )
    )

    if recipe is None:
        return None

    statement = (
        select(
            Item.id,
            Item.shortname,
            Item.display_name,
            Item.icon_url,
            RecipeIngredient.quantity,
        )
        .join(
            RecipeIngredient,
            RecipeIngredient.ingredient_item_id == Item.id,
        )
        .where(
            RecipeIngredient.recipe_id == recipe.id
        )
        .order_by(Item.display_name)
    )

    rows = db.execute(statement).mappings().all()

    return RecipeResponse(
        item_id=item_id,
        output_quantity=recipe.output_quantity,
        ingredients=[
            IngredientResponse.model_validate(row)
            for row in rows
        ],
    )


def get_item_uses(
    db: Session,
    item_id: int,
) -> list[ItemUsageResponse]:

    statement = (
        select(
            Item.id,
            Item.shortname,
            Item.display_name,
            Item.icon_url,
            RecipeIngredient.quantity,
        )
        .join(
            Recipe,
            Recipe.item_id == Item.id,
        )
        .join(
            RecipeIngredient,
            RecipeIngredient.recipe_id == Recipe.id,
        )
        .where(
            RecipeIngredient.ingredient_item_id == item_id
        )
        .order_by(Item.display_name)
    )

    rows = db.execute(statement).mappings().all()

    return [
        ItemUsageResponse.model_validate(row)
        for row in rows
    ]
