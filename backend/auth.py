"""Password hashing, cookie sessions, request checks and rate limits."""
import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from database import SessionLocal, get_db, utcnow
from errors import APIError
from models import AuthSession, User

COOKIE = "musicly_session"
_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("no such account")


def hash_password(value: str) -> str:
    return _hasher.hash(value)


def verify_password(value: str, hashed: str | None) -> bool:
    """Takes the same time for unknown accounts, so replies do not reveal who exists."""
    try:
        return _hasher.verify(hashed or _DUMMY_HASH, value) and hashed is not None
    except (VerificationError, InvalidHashError):
        return False


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def open_session(db: Session, user: User, response: Response) -> None:
    """The browser keeps the token in an HttpOnly cookie, out of reach of page scripts."""
    token = secrets.token_urlsafe(32)
    life = timedelta(days=settings.session_days)
    db.add(AuthSession(user_id=user.id, token_hash=_digest(token), expires_at=utcnow() + life))
    response.set_cookie(COOKIE, token, max_age=int(life.total_seconds()), httponly=True, samesite="lax",
                        secure=settings.cookie_secure, path="/")


def end_session(db: Session, request: Request, response: Response) -> None:
    row = _find(db, request)
    if row:
        db.delete(row)
    response.delete_cookie(COOKIE, path="/")


def end_other_sessions(db: Session, user: User, request: Request) -> None:
    keep = _find(db, request)
    for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id)):
        if keep is None or s.id != keep.id:
            db.delete(s)


def _find(db: Session, request: Request) -> AuthSession | None:
    token = request.cookies.get(COOKIE)
    return db.scalar(select(AuthSession).where(AuthSession.token_hash == _digest(token))) if token else None


def user_from_request(db: Session, request: Request) -> User:
    session = _find(db, request)
    if session is None or session.expires_at <= utcnow():
        raise APIError(401, "not_authenticated", "Sign in to continue.")
    return db.get(User, session.user_id)


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    return user_from_request(db, request)


def current_user_id(request: Request) -> str:
    """For media responses: checks the session without holding a database connection while streaming."""
    with SessionLocal() as db:
        return user_from_request(db, request).id


async def reject_cross_site(request: Request, call_next):
    """Browsers cannot add this header from another site without a CORS check, which blocks forged requests."""
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-musicly") != "1":
        from fastapi.responses import JSONResponse

        return JSONResponse({"error": {"code": "missing_header", "message": "Send the header X-Musicly: 1."}}, 403)
    return await call_next(request)


class RateLimit:
    """Sliding window per person (or address before sign-in). Kept in memory, so it suits one server process."""

    def __init__(self, name: str, times: int, seconds: int):
        self.name, self.times, self.seconds = name, times, seconds
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def __call__(self, request: Request) -> None:
        if not settings.rate_limits:
            return
        token = request.cookies.get(COOKIE)
        who = _digest(token) if token else (request.client.host if request.client else "unknown")
        cutoff = time.monotonic() - self.seconds
        with self.lock:
            q = self.hits[who]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.times:
                raise APIError(429, "slow_down", "That is a lot at once. Wait a minute and try again.")
            q.append(time.monotonic())
            if len(self.hits) > 5000:
                self.hits = defaultdict(deque, {k: v for k, v in self.hits.items() if v and v[-1] > cutoff})
