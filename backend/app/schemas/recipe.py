from pydantic import BaseModel


class IngredientResponse(BaseModel):
    id: int
    shortname: str
    display_name: str
    icon_url: str | None
    quantity: int


class RecipeResponse(BaseModel):
    item_id: int
    output_quantity: int | None
    ingredients: list[IngredientResponse]


class ItemUsageResponse(BaseModel):
    id: int
    shortname: str
    display_name: str
    icon_url: str | None
    quantity: int
