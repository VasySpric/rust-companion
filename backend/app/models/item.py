from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True)

    shortname: Mapped[str] = mapped_column(
        String(255),
        unique=True,
    )

    display_name: Mapped[str] = mapped_column(
        String(255),
        index=True,
    )

    description: Mapped[str | None] = mapped_column(Text)

    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id"),
        index=True,
    )

    icon_url: Mapped[str | None] = mapped_column(Text)

    is_craftable: Mapped[bool] = mapped_column(Boolean)

    stack_size: Mapped[int | None] = mapped_column()

    workbench_tier: Mapped[int | None] = mapped_column()

    acquisition: Mapped[str | None] = mapped_column(Text)

    details_loaded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )
