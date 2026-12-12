import httpx

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.services.catalog import sync_catalog
from app.services.rustwiki import fetch_all_items


def main() -> None:
    print("Starting catalog synchronization...")

    try:
        items = fetch_all_items()

        print(f"Downloaded {len(items)} items")

        with SessionLocal.begin() as db:
            result = sync_catalog(db, items)

        print("\nSynchronization completed successfully")
        print(f"New categories: {result['new_categories']}")
        print(f"Created: {result['created']}")
        print(f"Updated: {result['updated']}")
        print(f"Unchanged: {result['unchanged']}")
        print(f"Total: {result['total']}")

    except httpx.HTTPStatusError as error:
        print(f"API error: {error.response.status_code}")
        raise SystemExit(1)

    except httpx.RequestError as error:
        print(f"Connection error: {error}")
        raise SystemExit(1)

    except ValidationError as error:
        print(f"Validation error: {error}")
        raise SystemExit(1)

    except ValueError as error:
        print(f"Catalog error: {error}")
        raise SystemExit(1)

    except SQLAlchemyError as error:
        print(f"Database error: {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
