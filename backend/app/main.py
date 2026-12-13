from pathlib import Path
from subprocess import check_output

from fastapi import FastAPI

from app.middleware.request_logging import log_requests
from app.routers import categories, items, lists


app = FastAPI(
    title="API",
    version="0.4.0",
)


app.middleware("http")(log_requests)


app.include_router(categories.router)
app.include_router(items.router)
app.include_router(lists.router)


@app.get("/health", tags=["System"])
def health():
    return {"status": "ok"}


@app.get("/version", tags=["System"])
def version():
    commit = check_output(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=Path(__file__).parent,
        text=True,
    ).strip()

    return {
        "version": app.version,
        "git_commit": commit,
    }
