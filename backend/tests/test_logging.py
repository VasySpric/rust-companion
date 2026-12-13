from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import ApiKey
from app.services.rate_limiter import RateLimiter


def test_requests_within_limit():
    limiter = RateLimiter(
        max_requests=3,
        window=60,
    )

    assert limiter.check(1) is None
    assert limiter.check(1) is None
    assert limiter.check(1) is None


def test_rate_limit_exceeded():
    limiter = RateLimiter(
        max_requests=2,
        window=60,
    )

    limiter.check(1)
    limiter.check(1)

    retry_after = limiter.check(1)

    assert retry_after is not None
    assert retry_after > 0


def test_independent_api_keys():
    limiter = RateLimiter(
        max_requests=1,
        window=60,
    )

    assert limiter.check(1) is None
    assert limiter.check(1) is not None
    assert limiter.check(2) is None


def test_expired_requests():
    limiter = RateLimiter(
        max_requests=1,
        window=60,
    )

    with patch(
        "app.services.rate_limiter.monotonic",
        side_effect=[100, 130, 160],
    ):
        assert limiter.check(1) is None
        assert limiter.check(1) == 30
        assert limiter.check(1) is None


def test_http_rate_limit():
    db = Mock()

    db.scalar.return_value = ApiKey(
        id=1,
        label="Test",
        key_hash="a" * 64,
        is_active=True,
    )

    db.scalars.return_value.all.return_value = []

    def override_db():
        yield db

    limiter = RateLimiter(
        max_requests=2,
        window=60,
    )

    app.dependency_overrides[get_db] = override_db

    headers = {
        "X-API-Key": "test-key",
    }

    try:
        with patch(
            "app.dependencies.auth.rate_limiter",
            limiter,
        ):
            with TestClient(app) as client:
                first = client.get(
                    "/categories",
                    headers=headers,
                )

                second = client.get(
                    "/categories",
                    headers=headers,
                )

                third = client.get(
                    "/categories",
                    headers=headers,
                )

                assert first.status_code == 200
                assert second.status_code == 200
                assert third.status_code == 429

                assert "Retry-After" in third.headers
                assert int(third.headers["Retry-After"]) > 0

    finally:
        app.dependency_overrides.pop(get_db, None)
