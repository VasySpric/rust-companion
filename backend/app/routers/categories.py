from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_api_key
from app.models import Category


router = APIRouter(
    prefix="/categories",
    tags=["Categories"],
    dependencies=[Depends(get_current_api_key)],
)


@router.get("")
def get_categories(
    db: Session = Depends(get_db),
):
    statement = select(Category).order_by(Category.name)

    categories = db.scalars(statement).all()

    return [
        {
            "id": category.id,
            "slug": category.slug,
            "name": category.name,
        }
        for category in categories
    ]
