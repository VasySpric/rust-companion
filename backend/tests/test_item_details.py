from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import httpx
import pytest

from fastapi import HTTPException

from app.models import Item
from app.services.item_details import (
    ensure_item_details,
    is_cache_valid,
)


def test_missing_cache():
    assert is_cache_valid(None) is False


def test_valid_cache():
    loaded_at = datetime.now(timezone.utc) - timedelta(hours=1)

    assert is_cache_valid(loaded_at) is True


def test_expired_cache():
    loaded_at = datetime.now(timezone.utc) - timedelta(hours=25)

    assert is_cache_valid(loaded_at) is False


def test_cached_item_skips_external_request():
    db = Mock()
    db.scalar.return_value = None

    item = Item(
        id=1,
        shortname="box.wooden.large",
        details_loaded_at=datetime.now(timezone.utc),
    )

    db.get.return_value = item

    with patch(
        "app.services.item_details.fetch_item_details"
    ) as fetch:

        result = ensure_item_details(db, 1)

        assert result is item
        fetch.assert_not_called()


def test_external_failure_without_cache():
    db = Mock()
    db.scalar.return_value = None

    db.get.return_value = Item(
        id=1,
        shortname="box.wooden.large",
        details_loaded_at=None,
    )

    with patch(
        "app.services.item_details.fetch_item_details",
        side_effect=httpx.TimeoutException("Timeout"),
    ):

        with pytest.raises(HTTPException) as error:
            ensure_item_details(db, 1)

        assert error.value.status_code == 503

    db.rollback.assert_called_once()


def test_external_failure_with_expired_cache():
    db = Mock()
    db.scalar.return_value = None

    item = Item(
        id=1,
        shortname="box.wooden.large",
        details_loaded_at=(
            datetime.now(timezone.utc) - timedelta(hours=30)
        ),
    )

    db.get.return_value = item

    with patch(
        "app.services.item_details.fetch_item_details",
        side_effect=httpx.TimeoutException("Timeout"),
    ):

        result = ensure_item_details(db, 1)

        assert result is item

    db.rollback.assert_called_once()
