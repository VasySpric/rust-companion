from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_api_key
from app.models import ApiKey
from app.schemas.crafting_list import (
    CraftingListDetails,
    CraftingListResponse,
    ListItemCreate,
    ListItemResponse,
    ListItemUpdate,
    ListName,
)
from app.services import crafting_lists as service


router = APIRouter(
    prefix="/lists",
    tags=["Crafting Lists"],
)


Database = Annotated[Session, Depends(get_db)]
CurrentKey = Annotated[ApiKey, Depends(get_current_api_key)]


@router.get("", response_model=list[CraftingListResponse])
def list_crafting_lists(
    db: Database,
    key: CurrentKey,
):
    return service.get_user_lists(db, key.id)


@router.post(
    "",
    response_model=CraftingListResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_crafting_list(
    data: ListName,
    db: Database,
    key: CurrentKey,
):
    return service.create_list(
        db,
        key.id,
        data.name,
    )


@router.get(
    "/{list_id}",
    response_model=CraftingListDetails,
)
def read_crafting_list(
    list_id: int,
    db: Database,
    key: CurrentKey,
):
    return service.get_list_details(
        db,
        list_id,
        key.id,
    )


@router.patch(
    "/{list_id}",
    response_model=CraftingListResponse,
)
def update_crafting_list(
    list_id: int,
    data: ListName,
    db: Database,
    key: CurrentKey,
):
    return service.rename_list(
        db,
        list_id,
        key.id,
        data.name,
    )


@router.delete(
    "/{list_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_crafting_list(
    list_id: int,
    db: Database,
    key: CurrentKey,
):
    service.delete_list(db, list_id, key.id)

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


@router.post(
    "/{list_id}/items",
    response_model=ListItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_item(
    list_id: int,
    data: ListItemCreate,
    db: Database,
    key: CurrentKey,
):
    return service.add_list_item(
        db,
        list_id,
        key.id,
        data.item_id,
        data.quantity,
    )


@router.patch(
    "/{list_id}/items/{item_id}",
    response_model=ListItemResponse,
)
def update_item(
    list_id: int,
    item_id: int,
    data: ListItemUpdate,
    db: Database,
    key: CurrentKey,
):
    return service.update_list_item(
        db,
        list_id,
        key.id,
        item_id,
        data.quantity,
    )


@router.delete(
    "/{list_id}/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_item(
    list_id: int,
    item_id: int,
    db: Database,
    key: CurrentKey,
):
    service.remove_list_item(
        db,
        list_id,
        key.id,
        item_id,
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
