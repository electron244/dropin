"""Hangouts: plan, join, change, cancel."""
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, joinedload

import views
from auth import RateLimit, current_user
from database import get_db, utcnow
from errors import conflict, invalid, not_found
from models import Hangout, HangoutMember, User
from schemas import HangoutIn

router = APIRouter(prefix="/hangouts", tags=["Hangouts"])


def visible_hangouts(user: User):
    """Campus hangouts are decided by the campus stored on the server, not by anything the client sends."""
    joined = exists().where(HangoutMember.hangout_id == Hangout.id, HangoutMember.user_id == user.id)
    return or_(Hangout.campus_id.is_(None), Hangout.campus_id == (user.campus_id or "-"), Hangout.creator_id == user.id, joined)


def _get(db: Session, hangout_id: str, user: User) -> Hangout:
    h = db.scalar(select(Hangout).where(Hangout.id == hangout_id, visible_hangouts(user)))
    if h is None:
        raise not_found("This hangout")
    return h


def _detail(db: Session, h: Hangout, user: User) -> dict:
    db.refresh(h)
    return {**views.hangouts(db, [h], user)[0], "people": [views.person(m.user) for m in h.members]}


@router.get("")
def list_hangouts(when: Literal["upcoming", "past", "joined"] = "upcoming", q: str = "", page: int = Query(1, ge=1),
                  user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Upcoming, past or joined hangouts, with search."""
    stmt = select(Hangout).options(joinedload(Hangout.creator), joinedload(Hangout.campus)).where(visible_hangouts(user))
    cutoff = utcnow() - timedelta(hours=3)  # one that has just started still counts as upcoming
    if when == "past":
        stmt = stmt.where(Hangout.starts_at < cutoff).order_by(Hangout.starts_at.desc())
    else:
        stmt = stmt.where(Hangout.starts_at >= cutoff).order_by(Hangout.starts_at)
    if when == "joined":
        stmt = stmt.where(exists().where(HangoutMember.hangout_id == Hangout.id, HangoutMember.user_id == user.id))
    elif when == "upcoming":
        stmt = stmt.where(Hangout.cancelled_at.is_(None))
    if q.strip():
        t = views.like(q)
        stmt = stmt.where(or_(Hangout.title.ilike(t, escape="\\"), Hangout.location.ilike(t, escape="\\"), Hangout.description.ilike(t, escape="\\")))
    rows = db.scalars(stmt.limit(21).offset((page - 1) * 20)).all()
    return {"items": views.hangouts(db, rows[:20], user), "has_more": len(rows) > 20}


def _apply(h: Hangout, body: HangoutIn, user: User) -> None:
    if body.starts_at < utcnow():
        raise invalid("Choose a time in the future.")
    if body.starts_at > utcnow() + timedelta(days=366):
        raise invalid("Choose a date within the next year.")
    if body.campus_only and not user.campus_id:
        raise invalid("Add your campus to your profile before planning a campus-only hangout.")
    for k, v in body.model_dump(exclude={"campus_only"}).items():
        setattr(h, k, v)
    h.campus_id = user.campus_id if body.campus_only else None


@router.post("", status_code=201, dependencies=[Depends(RateLimit("hangout", 10, 600))])
def create(body: HangoutIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Plan a hangout. You are going automatically."""
    h = Hangout(creator_id=user.id)
    _apply(h, body, user)
    h.members = [HangoutMember(user_id=user.id)]
    db.add(h)
    db.commit()
    return _detail(db, h, user)


@router.get("/{hangout_id}")
def read(hangout_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """One hangout and who is going."""
    return _detail(db, _get(db, hangout_id, user), user)


@router.put("/{hangout_id}")
def update(hangout_id: str, body: HangoutIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Change your hangout. Everyone going is told."""
    h = _get(db, hangout_id, user)
    views.own(h, h.creator_id, user, "hangout")
    if h.cancelled_at or h.starts_at < utcnow():
        raise conflict("A past or cancelled hangout cannot be changed.")
    if body.capacity and body.capacity < len(h.members):
        raise conflict(f"{len(h.members)} people are already going.")
    _apply(h, body, user)
    for m in h.members:
        views.notify(db, m.user, user, "hangout_changed", h.id, h.title)
    db.commit()
    return _detail(db, h, user)


@router.post("/{hangout_id}/cancel")
def cancel(hangout_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Cancel your hangout. Everyone going is told."""
    h = _get(db, hangout_id, user)
    views.own(h, h.creator_id, user, "hangout")
    if h.cancelled_at or h.starts_at < utcnow():
        raise conflict("A past or cancelled hangout cannot be changed.")
    h.cancelled_at = utcnow()
    for m in h.members:
        views.notify(db, m.user, user, "hangout_cancelled", h.id, h.title)
    db.commit()
    return _detail(db, h, user)


@router.put("/{hangout_id}/join")
def join(hangout_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Say you are going. Refused when full."""
    h = _get(db, hangout_id, user)
    if h.cancelled_at or h.starts_at < utcnow():
        raise conflict("This hangout is over or cancelled.")
    if db.get(HangoutMember, (h.id, user.id)) is None:
        going = db.scalar(select(func.count()).select_from(HangoutMember).where(HangoutMember.hangout_id == h.id))
        if h.capacity and going >= h.capacity:
            raise conflict("This hangout is full.", "full")
        db.add(HangoutMember(hangout_id=h.id, user_id=user.id))
        views.notify(db, h.creator, user, "hangout_join", h.id, h.title)
        db.commit()
    return _detail(db, h, user)


@router.delete("/{hangout_id}/join")
def leave(hangout_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Say you are no longer going."""
    h = _get(db, hangout_id, user)
    if h.creator_id == user.id:
        raise conflict("You are hosting this. Cancel it instead.")
    if row := db.get(HangoutMember, (h.id, user.id)):
        db.delete(row)
        db.commit()
    return views.hangouts(db, [h], user)[0]
