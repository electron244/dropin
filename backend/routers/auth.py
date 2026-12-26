"""Registration, sign-in and account security."""
from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

import views
from auth import (RateLimit, current_user, end_other_sessions, end_session, hash_password, open_session, verify_password)
from config import settings
from database import get_db, utcnow
from errors import APIError, conflict, invalid
from models import Track, User
from schemas import DeleteAccountIn, LoginIn, PasswordIn, RegisterIn

router = APIRouter(prefix="/auth", tags=["Account"])


@router.post("/register", status_code=201, dependencies=[Depends(RateLimit("register", 10, 3600))])
def register(body: RegisterIn, response: Response, db: Session = Depends(get_db)):
    """Create an account and sign in."""
    if db.scalar(select(User.id).where(func.lower(User.username) == body.username.lower())):
        raise conflict("That username is taken.", "username_taken")
    if db.scalar(select(User.id).where(func.lower(User.email) == body.email.lower())):
        raise conflict("An account already uses this email.", "email_taken")
    user = User(username=body.username, email=body.email.lower(), display_name=body.display_name,
                password_hash=hash_password(body.password))
    db.add(user)
    db.flush()
    open_session(db, user, response)
    db.commit()
    return views.me(user)


@router.post("/login", dependencies=[Depends(RateLimit("login", 20, 300))])
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    """Sign in with a username or email. Sets the session cookie."""
    name = body.login.lower()
    user = db.scalar(select(User).where(or_(func.lower(User.username) == name, func.lower(User.email) == name)))
    if user and user.locked_until and user.locked_until > utcnow():
        raise APIError(429, "locked_out", f"Too many attempts. Try again in {settings.lockout_minutes} minutes.")
    if not verify_password(body.password, user.password_hash if user else None):
        if user:
            user.failed_logins += 1
            if user.failed_logins >= settings.max_failed_logins:
                user.failed_logins, user.locked_until = 0, utcnow() + timedelta(minutes=settings.lockout_minutes)
            db.commit()
        raise APIError(401, "bad_credentials", "The username or password is not right.")
    user.failed_logins, user.locked_until = 0, None
    open_session(db, user, response)
    db.commit()
    return views.me(user)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    """End this session."""
    end_session(db, request, response)
    db.commit()


@router.get("/me")
def me(user: User = Depends(current_user)):
    """Your account, privacy settings and preferences."""
    return views.me(user)


@router.post("/password", status_code=204, dependencies=[Depends(RateLimit("password", 10, 600))])
def change_password(body: PasswordIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Also signs out every other device."""
    if not verify_password(body.current_password, user.password_hash):
        raise invalid("The current password is not right.", "bad_credentials")
    user.password_hash = hash_password(body.new_password)
    end_other_sessions(db, user, request)
    db.commit()


@router.post("/delete-account", status_code=204, dependencies=[Depends(RateLimit("password", 10, 600))])
def delete_account(body: DeleteAccountIn, request: Request, response: Response, user: User = Depends(current_user),
                   db: Session = Depends(get_db)):
    """Removes the person and everything they made, including uploaded files."""
    if not verify_password(body.password, user.password_hash):
        raise invalid("The password is not right.", "bad_credentials")
    files = [settings.media_dir / f for f in db.scalars(select(Track.file).where(Track.uploaded_by == user.id))]
    if user.avatar:
        files.append(settings.media_dir / user.avatar)
    end_session(db, request, response)
    db.delete(user)
    db.commit()
    for f in files:
        f.unlink(missing_ok=True)
