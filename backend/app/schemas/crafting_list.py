from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ListName(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str = Field(min_length=1, max_length=150)


class ListItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=100000)


class ListItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(ge=1, le=100000)


class ListItemResponse(BaseModel):
    item_id: int
    shortname: str
    display_name: str
    icon_url: str | None
    quantity: int


class CraftingListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime


class CraftingListDetails(CraftingListResponse):
    items: list[ListItemResponse]
