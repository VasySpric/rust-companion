from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Recipe(Base):
    __tablename__ = "recipes"

    __table_args__ = (
        CheckConstraint(
            "output_quantity > 0",
            name="ck_recipes_output_quantity",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        unique=True,
    )

    output_quantity: Mapped[int | None] = mapped_column()


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_recipe_ingredients_quantity",
        ),
    )

    recipe_id: Mapped[int] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"),
        primary_key=True,
    )

    ingredient_item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id"),
        primary_key=True,
        index=True,
    )

    quantity: Mapped[int] = mapped_column()
