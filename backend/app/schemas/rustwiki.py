from pydantic import BaseModel, Field


class RustWikiItem(BaseModel):
    shortname: str = Field(min_length=1, max_length=255)
    display_name: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=100)
    icon_url: str | None = None
    is_craftable: bool


class RustWikiItemsPage(BaseModel):
    page: int = Field(ge=1)
    per_page: int = Field(ge=1)
    total: int = Field(ge=0)
    pages: int = Field(ge=0)
    results: list[RustWikiItem]
