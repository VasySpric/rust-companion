from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CraftingList(Base):
    __tablename__ = "crafting_lists"

    id: Mapped[int] = mapped_column(primary_key=True)

    owner_key_id: Mapped[int] = mapped_column(
        ForeignKey("api_keys.id"),
        index=True,
    )

    name: Mapped[str] = mapped_column(String(150))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )


class ListItem(Base):
    __tablename__ = "list_items"

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_list_items_quantity",
        ),
    )

    list_id: Mapped[int] = mapped_column(
        ForeignKey("crafting_lists.id", ondelete="CASCADE"),
        primary_key=True,
    )

    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id"),
        primary_key=True,
    )

    quantity: Mapped[int] = mapped_column()
