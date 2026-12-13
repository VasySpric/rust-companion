from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import CraftingList, Item, ListItem
from app.schemas.crafting_list import (
    CraftingListDetails,
    ListItemResponse,
)


def get_user_lists(
    db: Session,
    owner_key_id: int,
) -> list[CraftingList]:

    statement = (
        select(CraftingList)
        .where(
            CraftingList.owner_key_id == owner_key_id
        )
        .order_by(
            CraftingList.created_at.desc(),
            CraftingList.id.desc(),
        )
    )

    return list(db.scalars(statement).all())


def get_owned_list(
    db: Session,
    list_id: int,
    owner_key_id: int,
) -> CraftingList:

    statement = select(CraftingList).where(
        CraftingList.id == list_id,
        CraftingList.owner_key_id == owner_key_id,
    )

    crafting_list = db.scalar(statement)

    if crafting_list is None:
        raise HTTPException(
            status_code=404,
            detail="List not found",
        )

    return crafting_list


def create_list(
    db: Session,
    owner_key_id: int,
    name: str,
) -> CraftingList:

    crafting_list = CraftingList(
        name=name,
        owner_key_id=owner_key_id,
    )

    db.add(crafting_list)
    db.commit()
    db.refresh(crafting_list)

    return crafting_list


def get_list_details(
    db: Session,
    list_id: int,
    owner_key_id: int,
) -> CraftingListDetails:

    crafting_list = get_owned_list(
        db,
        list_id,
        owner_key_id,
    )

    statement = (
        select(
            Item.id.label("item_id"),
            Item.shortname,
            Item.display_name,
            Item.icon_url,
            ListItem.quantity,
        )
        .join(
            ListItem,
            ListItem.item_id == Item.id,
        )
        .where(ListItem.list_id == list_id)
        .order_by(Item.display_name, Item.id)
    )

    rows = db.execute(statement).mappings().all()

    return CraftingListDetails(
        id=crafting_list.id,
        name=crafting_list.name,
        created_at=crafting_list.created_at,
        items=[
            ListItemResponse.model_validate(row)
            for row in rows
        ],
    )


def rename_list(
    db: Session,
    list_id: int,
    owner_key_id: int,
    name: str,
) -> CraftingList:

    crafting_list = get_owned_list(
        db,
        list_id,
        owner_key_id,
    )

    crafting_list.name = name

    db.commit()
    db.refresh(crafting_list)

    return crafting_list


def delete_list(
    db: Session,
    list_id: int,
    owner_key_id: int,
) -> None:

    crafting_list = get_owned_list(
        db,
        list_id,
        owner_key_id,
    )

    db.delete(crafting_list)
    db.commit()


def add_list_item(
    db: Session,
    list_id: int,
    owner_key_id: int,
    item_id: int,
    quantity: int,
) -> ListItemResponse:

    get_owned_list(db, list_id, owner_key_id)

    item = db.get(Item, item_id)

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Item not found",
        )

    existing = db.get(ListItem, (list_id, item_id))

    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="Item already exists in this list",
        )

    list_item = ListItem(
        list_id=list_id,
        item_id=item_id,
        quantity=quantity,
    )

    db.add(list_item)

    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()

        if getattr(error.orig, "sqlstate", None) == "23505":
            raise HTTPException(
                status_code=409,
                detail="Item already exists in this list",
            ) from error

        raise

    return ListItemResponse(
        item_id=item.id,
        shortname=item.shortname,
        display_name=item.display_name,
        icon_url=item.icon_url,
        quantity=quantity,
    )


def update_list_item(
    db: Session,
    list_id: int,
    owner_key_id: int,
    item_id: int,
    quantity: int,
) -> ListItemResponse:

    get_owned_list(db, list_id, owner_key_id)

    list_item = db.get(ListItem, (list_id, item_id))

    if list_item is None:
        raise HTTPException(
            status_code=404,
            detail="List item not found",
        )

    item = db.get(Item, item_id)

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Item not found",
        )

    list_item.quantity = quantity

    db.commit()

    return ListItemResponse(
        item_id=item.id,
        shortname=item.shortname,
        display_name=item.display_name,
        icon_url=item.icon_url,
        quantity=quantity,
    )


def remove_list_item(
    db: Session,
    list_id: int,
    owner_key_id: int,
    item_id: int,
) -> None:

    get_owned_list(db, list_id, owner_key_id)

    list_item = db.get(ListItem, (list_id, item_id))

    if list_item is None:
        raise HTTPException(
            status_code=404,
            detail="List item not found",
        )

    db.delete(list_item)
    db.commit()
