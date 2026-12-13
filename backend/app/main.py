from pathlib import Path
from subprocess import check_output

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.middleware.request_logging import log_requests
from app.routers import categories, crafting, items, lists


app = FastAPI(
    title="API",
    version="0.6.0",
)


app.middleware("http")(log_requests)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "https://vasyl-vishchur.politechlinux.webuniverseua.com",
    ],
    allow_credentials=False,
    allow_methods=[
        "GET",
        "POST",
        "PATCH",
        "DELETE",
    ],
    allow_headers=[
        "Content-Type",
        "X-API-Key",
    ],
    expose_headers=[
        "Retry-After",
    ],
)


app.include_router(categories.router)
app.include_router(items.router)
app.include_router(lists.router)
app.include_router(crafting.router)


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
