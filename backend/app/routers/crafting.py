from collections import Counter
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_api_key
from app.models import Item, Recipe
from app.schemas.recipe import IngredientResponse
from app.services.recipes import get_recipe

MAX_DEPTH = 12
# Game batch sizes, never inventory stack sizes. Database values take priority.
KNOWN_OUTPUT = {"lowgradefuel": 4, "gears": 1}


router = APIRouter(
    prefix="/crafting", tags=["Crafting"],
    dependencies=[Depends(get_current_api_key)],
)


class Position(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: int = Field(strict=True, ge=1, le=2147483647)
    quantity: int = Field(strict=True, ge=1, le=100000)


class Calculation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["basic", "recursive"] = "basic"
    unit: Literal["items", "batches"] = "items"
    items: list[Position] = Field(min_length=1, max_length=100)


class Batch(BaseModel):
    item_id: int
    display_name: str
    batches: int
    surplus: int | None


class Node(BaseModel):
    item_id: int
    display_name: str
    icon_url: str | None
    ingredients: list[IngredientResponse]


class Result(BaseModel):
    estimated: list[str] = Field(default_factory=list)
    unresolved: list[int] = Field(default_factory=list)
    roots: list[int] = Field(default_factory=list)
    nodes: list[Node] = Field(default_factory=list)
    batches: list[Batch]
    totals: list[IngredientResponse]


@router.post("/calculate")
def calculate(data: Calculation, db: Session = Depends(get_db)) -> Result:
    demand = Counter()
    for row in data.items:
        demand[row.item_id] += row.quantity

    stored = set(db.execute(select(Recipe.item_id)).scalars().all())
    targets = []
    for item_id in demand:
        item = db.get(Item, item_id)
        if item is None:
            raise HTTPException(404, "Item not found")
        if item_id not in stored:
            raise HTTPException(422, {"code": "unsupported", "item_id": item_id})
        targets.append(item)

    recursive = data.mode == "recursive"
    order = []
    recipes = {}
    materials = {}
    heights = {}

    def visit(item, path):
        if item.id in path:
            raise HTTPException(409, {"code": "cycle", "item_id": item.id})
        if len(path) + heights.get(item.id, 1) > MAX_DEPTH:
            raise HTTPException(409, {"code": "depth", "item_id": item.id})
        if item.id in recipes:
            return heights[item.id]

        recipe = get_recipe(db, item.id)
        if not recipe or not recipe.ingredients:
            raise HTTPException(409, {"code": "missing", "item_id": item.id})

        height = 1
        for material in recipe.ingredients:
            materials[material.id] = material
            if recursive and material.id in stored:
                child = db.get(Item, material.id)
                if child is None:
                    raise HTTPException(409, {"code": "missing", "item_id": material.id})
                height = max(height, 1 + visit(child, path | {item.id}))
        recipes[item.id] = recipe
        heights[item.id] = height
        order.append(item)
        return height

    for target in targets:
        visit(target, set())

    # Process every parent before its children, pooling shared demand.
    needed = Counter()
    if data.unit == "items":
        needed.update(demand)
    batches = []
    nodes = []
    estimated = []
    totals = Counter()
    for item in reversed(order):
        recipe = recipes[item.id]
        count = demand[item.id] if data.unit == "batches" else 0
        surplus = None
        if needed[item.id]:
            size = recipe.output_quantity or KNOWN_OUTPUT.get(item.shortname)
            if not size:
                if data.unit == "items" and item.id in demand:
                    raise HTTPException(409, {"code": "yield", "item_id": item.id,
                                              "name": item.display_name})
                estimated.append(item.display_name)
                size = 1
            extra = (needed[item.id] + size - 1) // size
            surplus = extra * size - needed[item.id]
            count += extra

        batches.append(Batch(item_id=item.id, display_name=item.display_name,
                             batches=count, surplus=surplus))
        edges = []
        for material in recipe.ingredients:
            amount = count * material.quantity
            pool = needed if recursive and material.id in recipes else totals
            pool[material.id] += amount
            if pool[material.id] > 2**53 - 1:
                raise HTTPException(422, {"code": "overflow", "item_id": material.id})
            edges.append(material.model_copy(update={"quantity": amount}))
        if recursive:
            nodes.append(Node(item_id=item.id, display_name=item.display_name,
                              icon_url=item.icon_url, ingredients=edges))

    rows = [materials[key].model_copy(update={"quantity": value})
            for key, value in totals.items()]
    unresolved = []
    if recursive and totals:
        unresolved = list(db.scalars(select(Item.id).where(
            Item.id.in_(list(totals)), Item.is_craftable.is_(True)
        )).all())
    return Result(estimated=estimated, unresolved=unresolved, roots=list(demand) if recursive else [], nodes=nodes,
                  batches=batches, totals=sorted(rows, key=lambda row: (row.display_name, row.id)))
