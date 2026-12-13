from datetime import datetime

from pydantic import BaseModel


class ItemSummary(BaseModel):
    id: int
    shortname: str
    display_name: str
    category: str
    icon_url: str | None
    is_craftable: bool


class ItemDetails(ItemSummary):
    has_recipe: bool = False
    description: str | None
    stack_size: int | None
    workbench_tier: int | None
    acquisition: str | None
    details_loaded_at: datetime | None


class ItemPage(BaseModel):
    page: int
    limit: int
    total: int
    pages: int
    results: list[ItemSummary]
