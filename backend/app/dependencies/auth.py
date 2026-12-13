from fastapi import (
    Depends,
    HTTPException,
    Request,
    Security,
    status,
)
from fastapi.security import APIKeyHeader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ApiKey
from app.services.rate_limiter import rate_limiter
from app.services.security import hash_api_key


api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
)


def get_current_api_key(
    request: Request,
    api_key: str | None = Security(api_key_header),
    db: Session = Depends(get_db),
) -> ApiKey:

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "APIKey"},
        )

    key_hash = hash_api_key(api_key)

    statement = select(ApiKey).where(
        ApiKey.key_hash == key_hash,
        ApiKey.is_active.is_(True),
    )

    current_key = db.scalar(statement)

    if current_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "APIKey"},
        )

    request.state.api_key_id = current_key.id

    retry_after = rate_limiter.check(current_key.id)

    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={
                "Retry-After": str(retry_after),
            },
        )

    return current_key
