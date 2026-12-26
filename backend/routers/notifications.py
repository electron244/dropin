"""Notification history and the small poll that keeps badges current."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

import views
from auth import current_user
from database import get_db, utcnow
from errors import not_found
from models import Follow, Notification, User
from routers.chats import unread_total

router = APIRouter(tags=["Notifications"])


@router.get("/pulse")
def pulse(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Unread counts for the badges."""
    count = lambda *w: db.scalar(select(func.count()).where(*w))  # noqa: E731
    return {"unread_notifications": count(Notification.user_id == user.id, Notification.read_at.is_(None), Notification.kind != "message"),
            "unread_messages": unread_total(db, user), "follow_requests": count(Follow.followee_id == user.id, ~Follow.accepted)}


@router.get("/notifications")
def history(page: int = Query(1, ge=1), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Your notifications, newest first."""
    rows = db.scalars(select(Notification).options(joinedload(Notification.actor)).where(Notification.user_id == user.id, Notification.kind != "message")
                      .order_by(Notification.created_at.desc()).limit(26).offset((page - 1) * 25)).all()
    return {"items": [{"id": n.id, "kind": n.kind, "actor": views.person(n.actor), "target_id": n.target_id, "text": n.text,
                       "created_at": n.created_at, "read": n.read_at is not None} for n in rows[:25]], "has_more": len(rows) > 25}


@router.post("/notifications/read-all", status_code=204)
def read_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Mark everything as read."""
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))):
        n.read_at = utcnow()
    db.commit()


@router.post("/notifications/{notification_id}/read", status_code=204)
def read_one(notification_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Mark one as read."""
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise not_found("This notification")
    n.read_at = n.read_at or utcnow()
    db.commit()
