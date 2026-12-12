from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category, Item
from app.schemas.rustwiki import RustWikiItem


def sync_catalog(
    db: Session,
    items: list[RustWikiItem],
) -> dict[str, int]:

    categories = {
        category.slug: category
        for category in db.scalars(select(Category))
    }

    existing_items = {
        item.shortname: item
        for item in db.scalars(select(Item))
    }

    new_categories = 0
    created = 0
    updated = 0
    unchanged = 0

    for slug in sorted({item.category for item in items}):
        if slug not in categories:
            category = Category(
                slug=slug,
                name=slug.replace("_", " ").title(),
            )

            db.add(category)
            categories[slug] = category
            new_categories += 1

    db.flush()

    for item_data in items:
        category = categories[item_data.category]
        item = existing_items.get(item_data.shortname)

        if item is None:
            item = Item(
                shortname=item_data.shortname,
                display_name=item_data.display_name,
                category_id=category.id,
                icon_url=item_data.icon_url,
                is_craftable=item_data.is_craftable,
            )

            db.add(item)
            existing_items[item.shortname] = item

            created += 1
            continue

        changed = (
            item.display_name != item_data.display_name
            or item.category_id != category.id
            or item.icon_url != item_data.icon_url
            or item.is_craftable != item_data.is_craftable
        )

        if changed:
            item.display_name = item_data.display_name
            item.category_id = category.id
            item.icon_url = item_data.icon_url
            item.is_craftable = item_data.is_craftable

            updated += 1
        else:
            unchanged += 1

    return {
        "new_categories": new_categories,
        "created": created,
        "updated": updated,
        "unchanged": unchanged,
        "total": len(items),
    }
