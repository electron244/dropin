"""Direct messages. Clients ask for what is new every few seconds; there is no live socket."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

import views
from auth import RateLimit, current_user
from database import get_db, utcnow
from errors import APIError, invalid, not_found
from models import Conversation, ConversationMember, Message, Notification, User
from schemas import MessageIn, ReadIn

router = APIRouter(prefix="/chats", tags=["Chat"])


def _membership(db: Session, conversation_id: str, user: User) -> ConversationMember:
    """Everything about a conversation goes through here. Outsiders see 'not found'."""
    m = db.get(ConversationMember, (conversation_id, user.id))
    if m is None:
        raise not_found("This conversation")
    return m


def _message(db: Session, m: Message, user: User) -> dict:
    return {"seq": m.seq, "body": m.body, "track": views.track(db, m.track, user), "mine": m.sender_id == user.id,
            "client_key": m.client_key if m.sender_id == user.id else None, "created_at": m.created_at}


def unread_total(db: Session, user: User) -> int:
    return db.scalar(select(func.count(Message.seq)).join(ConversationMember, ConversationMember.conversation_id == Message.conversation_id)
                     .where(ConversationMember.user_id == user.id, Message.sender_id != user.id, Message.seq > ConversationMember.last_read_seq))


def _conversations(db: Session, rows: list[Conversation], user: User) -> list[dict]:
    out = []
    for c in rows:
        mine = next(m for m in c.members if m.user_id == user.id)
        other = next((m for m in c.members if m.user_id != user.id), None)
        last = db.scalar(select(Message).where(Message.conversation_id == c.id).order_by(Message.seq.desc()).limit(1))
        unread = db.scalar(select(func.count(Message.seq)).where(Message.conversation_id == c.id, Message.sender_id != user.id, Message.seq > mine.last_read_seq))
        out.append({"id": c.id, "with": views.person(other.user) if other else None, "unread": unread, "their_read_seq": other.last_read_seq if other else 0,
                    "last": _message(db, last, user) if last else None})
    return out


@router.get("")
def conversations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Your conversations, with unread counts."""
    rows = db.scalars(select(Conversation).join(ConversationMember).options(selectinload(Conversation.members).joinedload(ConversationMember.user))
                      .where(ConversationMember.user_id == user.id).order_by(Conversation.updated_at.desc()).limit(100)).all()
    return _conversations(db, rows, user)


def _may_message(db: Session, sender: User, to: User) -> None:
    if to.messages_from == "following" and not views.follows(db, to.id, sender.id):
        raise APIError(403, "messages_closed", f"{to.display_name} only accepts messages from people they follow.")


@router.post("/with/{username}")
def open_with(username: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Open the conversation with someone, or start it."""
    other = views.get_user(db, username)
    if other.id == user.id:
        raise invalid("Choose someone else to message.")
    key = ":".join(sorted((user.id, other.id)))
    c = db.scalar(select(Conversation).where(Conversation.pair_key == key))
    if c is None:
        _may_message(db, user, other)
        c = Conversation(pair_key=key, members=[ConversationMember(user_id=user.id), ConversationMember(user_id=other.id)])
        db.add(c)
        db.commit()
    return _conversations(db, [c], user)[0]


@router.get("/{conversation_id}")
def read(conversation_id: str, after: int = Query(0, ge=0), before: int | None = Query(None, ge=1),
         user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The latest 40 messages, older ones with `before`, or only new ones with `after`."""
    mine = _membership(db, conversation_id, user)
    stmt = select(Message).where(Message.conversation_id == mine.conversation_id)
    if after:
        rows, more = db.scalars(stmt.where(Message.seq > after).order_by(Message.seq).limit(200)).all(), False
    else:
        if before:
            stmt = stmt.where(Message.seq < before)
        rows = db.scalars(stmt.order_by(Message.seq.desc()).limit(41)).all()
        more, rows = len(rows) > 40, rows[:40][::-1]
    return {**_conversations(db, [db.get(Conversation, conversation_id)], user)[0], "messages": [_message(db, m, user) for m in rows], "has_older": more}


@router.post("/{conversation_id}/messages", status_code=201, dependencies=[Depends(RateLimit("message", 60, 60))])
def send(conversation_id: str, body: MessageIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Send a message. Repeating the same key stores it once."""
    _membership(db, conversation_id, user)
    earlier = db.scalar(select(Message).where(Message.sender_id == user.id, Message.client_key == body.client_key))
    if earlier:
        if earlier.conversation_id != conversation_id:
            raise invalid("This message key was already used.")
        return _message(db, earlier, user)
    if not body.body and not body.track_id:
        raise invalid("Write a message first.")
    if body.track_id and not views.get_track(db, body.track_id, user).is_public:
        raise invalid("Make this track public before sharing it.")
    c = db.get(Conversation, conversation_id)
    other = next((m.user for m in c.members if m.user_id != user.id), None)
    if other is None:
        raise APIError(409, "account_deleted", "This person no longer has an account.")
    _may_message(db, user, other)
    m = Message(conversation_id=c.id, sender_id=user.id, body=body.body, track_id=body.track_id, client_key=body.client_key)
    db.add(m)
    c.updated_at = utcnow()
    views.notify(db, other, user, "message", c.id)
    db.commit()
    return _message(db, m, user)


@router.post("/{conversation_id}/read", status_code=204)
def mark_read(conversation_id: str, body: ReadIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Mark messages as read up to a point."""
    mine = _membership(db, conversation_id, user)
    newest = db.scalar(select(func.max(Message.seq)).where(Message.conversation_id == conversation_id)) or 0
    mine.last_read_seq = max(mine.last_read_seq, min(body.seq, newest))
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.kind == "message",
                                                   Notification.target_id == conversation_id, Notification.read_at.is_(None))):
        n.read_at = utcnow()
    db.commit()
