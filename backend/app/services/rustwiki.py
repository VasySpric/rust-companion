import httpx

from app.config import settings
from app.schemas.rustwiki import RustWikiItem, RustWikiItemsPage, RustWikiItemResponse


BASE_URL = "https://rust.wiki/api/v1/"
PAGE_SIZE = 200


def fetch_all_items() -> list[RustWikiItem]:
    items = []
    page = 1
    expected_total = None

    headers = {
        "X-API-Key": settings.rust_wiki_api_key,
    }

    with httpx.Client(
        base_url=BASE_URL,
        headers=headers,
        timeout=20.0,
    ) as client:

        while True:
            response = client.get(
                "items",
                params={
                    "page": page,
                    "per_page": PAGE_SIZE,
                },
            )

            response.raise_for_status()

            data = RustWikiItemsPage.model_validate(
                response.json()
            )

            if data.page != page:
                raise ValueError("Unexpected page number")

            if expected_total is None:
                expected_total = data.total

            if data.total != expected_total:
                raise ValueError("Catalog changed during synchronization")

            items.extend(data.results)

            print(
                f"Page {page}/{data.pages}: "
                f"{len(data.results)} items"
            )

            if page >= data.pages:
                break

            if not data.results:
                raise ValueError("Unexpected empty page")

            page += 1

    if len(items) != expected_total:
        raise ValueError("Incomplete catalog response")

    if not items:
        raise ValueError("Catalog is empty")

    shortnames = {item.shortname for item in items}

    if len(shortnames) != len(items):
        raise ValueError("Duplicate items received")

    return items


def fetch_item_details(shortname: str) -> RustWikiItemResponse:
    headers = {
        "X-API-Key": settings.rust_wiki_api_key,
    }

    with httpx.Client(
        base_url=BASE_URL,
        headers=headers,
        timeout=10.0,
    ) as client:

        response = client.get(f"items/{shortname}")

        response.raise_for_status()

        data = RustWikiItemResponse.model_validate(
            response.json()
        )

        if data.item.shortname != shortname:
            raise ValueError("Unexpected item received")

        return data
