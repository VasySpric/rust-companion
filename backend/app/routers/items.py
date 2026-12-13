from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_api_key
from app.models import Item
from app.schemas.item import ItemDetails, ItemPage
from app.schemas.recipe import (
    ItemUsageResponse,
    RecipeResponse,
)
from app.services.item_details import ensure_item_details
from app.services.items import get_item_by_id, get_items
from app.services.recipes import (
    SUPPORTED_RECIPES,
    get_item_uses,
    get_recipe,
)


router = APIRouter(
    prefix="/items",
    tags=["Items"],
    dependencies=[Depends(get_current_api_key)],
)


@router.get("", response_model=ItemPage)
def list_items(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    q: str | None = Query(default=None, max_length=100),
    category: str | None = Query(
        default=None,
        max_length=100,
    ),
    is_craftable: bool | None = None,
    db: Session = Depends(get_db),
) -> ItemPage:

    return get_items(
        db=db,
        page=page,
        limit=limit,
        q=q,
        category=category,
        is_craftable=is_craftable,
    )


@router.get("/{item_id}", response_model=ItemDetails)
def read_item(
    item_id: int,
    db: Session = Depends(get_db),
) -> ItemDetails:

    ensure_item_details(db, item_id)

    item = get_item_by_id(db, item_id)

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Item not found",
        )

    return item


@router.get(
    "/{item_id}/recipe",
    response_model=RecipeResponse,
)
def read_recipe(
    item_id: int,
    db: Session = Depends(get_db),
) -> RecipeResponse:

    recipe = get_recipe(db, item_id)
    if recipe is None:
        item = db.get(Item, item_id)
        if item and item.shortname in SUPPORTED_RECIPES:
            ensure_item_details(db, item_id)
            recipe = get_recipe(db, item_id)

    if recipe is None:
        raise HTTPException(
            status_code=404,
            detail="Recipe not found",
        )

    return recipe


@router.get(
    "/{item_id}/uses",
    response_model=list[ItemUsageResponse],
    summary="Get usages in locally stored recipes",
)
def read_item_uses(
    item_id: int,
    db: Session = Depends(get_db),
) -> list[ItemUsageResponse]:

    item = db.get(Item, item_id)

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Item not found",
        )

    return get_item_uses(db, item_id)
