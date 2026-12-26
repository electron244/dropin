"""Musicly API. Run: python -m uvicorn main:app --port 8010"""
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

import errors
from auth import reject_cross_site
from config import settings
from database import get_db, write_session
from library import sync_library
from migrate import migrate, pending
from routers import auth, chats, games, hangouts, music, notifications, playlists, posts, users


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.auto_migrate:
        migrate()
    current, head = pending()
    if current != head:
        raise RuntimeError("The database is not up to date. Run: python manage.py migrate")
    with write_session() as db:
        sync_library(db)
    yield


app = FastAPI(
    title="Musicly API", version="1.0.0", lifespan=lifespan,
    description="Campus music and social app. Signing in sets an HttpOnly cookie. Requests that change something must send "
    "`X-Musicly: 1`. Errors share one shape: `{\"error\": {\"code\", \"message\", \"fields\"}}`.",
)
errors.install(app)
app.middleware("http")(reject_cross_site)


@app.middleware("http")
async def safe_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


if settings.cors_list:
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_credentials=True, allow_methods=["*"],
                       allow_headers=["Content-Type", "X-Musicly"])


@app.get("/health", tags=["Health"])
def health(db: Session = Depends(get_db)):
    """Whether the API and its database are working."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}


api = APIRouter(prefix="/api")
for module in (auth, users, music, playlists, posts, chats, hangouts, notifications, games):
    api.include_router(module.router)
app.include_router(api)
