import logging

from datetime import datetime, timezone
from time import perf_counter

from fastapi import Request


logger = logging.getLogger("uvicorn.error")


async def log_requests(request: Request, call_next):
    started_at = datetime.now(timezone.utc)
    start_time = perf_counter()

    status_code = 500

    try:
        response = await call_next(request)

        status_code = response.status_code

        return response

    finally:
        duration_ms = (perf_counter() - start_time) * 1000

        key_id = getattr(
            request.state,
            "api_key_id",
            None,
        )

        route = request.scope.get("route")

        path = getattr(
            route,
            "path",
            "<unmatched>",
        )

        logger.info(
            "time=%s key_id=%s method=%s path=%s "
            "status=%s duration_ms=%.2f",
            started_at.isoformat(),
            key_id if key_id is not None else "-",
            request.method,
            path,
            status_code,
            duration_ms,
        )
