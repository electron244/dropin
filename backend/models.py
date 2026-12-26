"""Database tables."""
from datetime import datetime

from sqlalchemy import (JSON, Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base, UTCDateTime, new_id, utcnow


def pk():
    return mapped_column(String(32), primary_key=True, default=new_id)


def fk(target: str, ondelete="CASCADE", **kw):
    return mapped_column(String(32), ForeignKey(target, ondelete=ondelete), **{"index": True, **kw})


def now(**kw):
    return mapped_column(UTCDateTime, default=utcnow, **kw)


class Campus(Base):
    __tablename__ = "campuses"
    id: Mapped[str] = pk()
    name: Mapped[str] = mapped_column(String(120), unique=True)
    email_domain: Mapped[str] = mapped_column(String(120), default="")  # when set, joining needs a matching email


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = pk()
    username: Mapped[str] = mapped_column(String(24))
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(60))
    bio: Mapped[str] = mapped_column(String(300), default="")
    avatar: Mapped[str] = mapped_column(String(60), default="")
    campus_id: Mapped[str | None] = fk("campuses.id", "SET NULL", nullable=True)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False)
    messages_from: Mapped[str] = mapped_column(String(10), default="everyone")
    share_listening: Mapped[bool] = mapped_column(Boolean, default=True)
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = now()
    campus: Mapped[Campus | None] = relationship()
    __table_args__ = (
        Index("uq_users_username", func.lower(username), unique=True),
        Index("uq_users_email", func.lower(email), unique=True),
        CheckConstraint("messages_from IN ('everyone', 'following')", name="messages_from"),
    )


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = now()
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Follow(Base):
    __tablename__ = "follows"
    follower_id: Mapped[str] = fk("users.id", primary_key=True, index=False)
    followee_id: Mapped[str] = fk("users.id", primary_key=True)
    accepted: Mapped[bool] = mapped_column(Boolean, default=True)  # false while a private account decides
    created_at: Mapped[datetime] = now()
    __table_args__ = (CheckConstraint("follower_id <> followee_id", name="not_self"),)


class Track(Base):
    __tablename__ = "tracks"
    id: Mapped[str] = pk()
    slug: Mapped[str | None] = mapped_column(String(60), unique=True)  # set for the bundled library
    title: Mapped[str] = mapped_column(String(120), index=True)
    artist: Mapped[str] = mapped_column(String(120))
    album: Mapped[str] = mapped_column(String(120), default="")
    genre: Mapped[str] = mapped_column(String(40), default="")
    mood: Mapped[str] = mapped_column(String(20), default="", index=True)
    license: Mapped[str] = mapped_column(String(160))
    file: Mapped[str] = mapped_column(String(80))
    mime: Mapped[str] = mapped_column(String(40))
    duration_ms: Mapped[int] = mapped_column(Integer)
    bpm: Mapped[int | None] = mapped_column(Integer)
    peaks: Mapped[list] = mapped_column(JSON, default=list)  # 0-100 loudness samples across the track
    uploaded_by: Mapped[str | None] = fk("users.id", nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = now()
    uploader: Mapped[User | None] = relationship(foreign_keys=[uploaded_by])
    __table_args__ = (CheckConstraint("duration_ms > 0", name="duration"),)


class Play(Base):
    """One real listen: at least 30 seconds, or half of a shorter track."""

    __tablename__ = "plays"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    track_id: Mapped[str] = fk("tracks.id")
    created_at: Mapped[datetime] = now(index=True)


class Favorite(Base):
    __tablename__ = "favorites"
    user_id: Mapped[str] = fk("users.id", primary_key=True, index=False)
    track_id: Mapped[str] = fk("tracks.id", primary_key=True)
    created_at: Mapped[datetime] = now()


class Playlist(Base):
    __tablename__ = "playlists"
    id: Mapped[str] = pk()
    owner_id: Mapped[str] = fk("users.id")
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(300), default="")
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = now()
    updated_at: Mapped[datetime] = now()
    owner: Mapped[User] = relationship()
    items: Mapped[list["PlaylistItem"]] = relationship(order_by="PlaylistItem.position", cascade="all, delete-orphan")


class PlaylistItem(Base):
    __tablename__ = "playlist_items"
    id: Mapped[str] = pk()
    playlist_id: Mapped[str] = fk("playlists.id")
    track_id: Mapped[str] = fk("tracks.id")
    position: Mapped[int] = mapped_column(Integer)
    added_at: Mapped[datetime] = now()
    track: Mapped[Track] = relationship()
    __table_args__ = (UniqueConstraint("playlist_id", "track_id"),)


class Station(Base):
    """Either a scheduled loop of library tracks, or an external stream the operator is allowed to use."""

    __tablename__ = "stations"
    id: Mapped[str] = pk()
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(200), default="")
    genre: Mapped[str] = mapped_column(String(40), default="")
    stream_url: Mapped[str] = mapped_column(String(500), default="")
    track_slugs: Mapped[list] = mapped_column(JSON, default=list)


class Post(Base):
    __tablename__ = "posts"
    id: Mapped[str] = pk()
    author_id: Mapped[str] = fk("users.id")
    body: Mapped[str] = mapped_column(String(600), default="")
    track_id: Mapped[str | None] = fk("tracks.id", "SET NULL", nullable=True)
    playlist_id: Mapped[str | None] = fk("playlists.id", "SET NULL", nullable=True)
    followers_only: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = now(index=True)
    edited_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    author: Mapped[User] = relationship()
    track: Mapped[Track | None] = relationship()
    playlist: Mapped[Playlist | None] = relationship()


class Like(Base):
    __tablename__ = "likes"
    post_id: Mapped[str] = fk("posts.id", primary_key=True, index=False)
    user_id: Mapped[str] = fk("users.id", primary_key=True)
    created_at: Mapped[datetime] = now()


class Comment(Base):
    __tablename__ = "comments"
    id: Mapped[str] = pk()
    post_id: Mapped[str] = fk("posts.id")
    author_id: Mapped[str] = fk("users.id")
    body: Mapped[str] = mapped_column(String(400))
    created_at: Mapped[datetime] = now()
    author: Mapped[User] = relationship()


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = pk()
    pair_key: Mapped[str] = mapped_column(String(70), unique=True)  # sorted user ids: one conversation per pair
    updated_at: Mapped[datetime] = now(index=True)
    members: Mapped[list["ConversationMember"]] = relationship()


class ConversationMember(Base):
    __tablename__ = "conversation_members"
    conversation_id: Mapped[str] = fk("conversations.id", primary_key=True, index=False)
    user_id: Mapped[str] = fk("users.id", primary_key=True)
    last_read_seq: Mapped[int] = mapped_column(Integer, default=0)
    user: Mapped[User] = relationship()


class Message(Base):
    __tablename__ = "messages"
    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = fk("conversations.id")
    sender_id: Mapped[str] = fk("users.id")
    body: Mapped[str] = mapped_column(Text, default="")
    track_id: Mapped[str | None] = fk("tracks.id", "SET NULL", nullable=True)
    client_key: Mapped[str] = mapped_column(String(64))  # a retried send is stored once
    created_at: Mapped[datetime] = now()
    track: Mapped[Track | None] = relationship()
    __table_args__ = (UniqueConstraint("sender_id", "client_key", name="uq_messages_client_key"), {"sqlite_autoincrement": True})


class Hangout(Base):
    __tablename__ = "hangouts"
    id: Mapped[str] = pk()
    creator_id: Mapped[str] = fk("users.id")
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(800), default="")
    location: Mapped[str] = mapped_column(String(160))
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    capacity: Mapped[int | None] = mapped_column(Integer)
    campus_id: Mapped[str | None] = fk("campuses.id", "SET NULL", nullable=True)  # when set, only that campus can see and join
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = now()
    creator: Mapped[User] = relationship()
    campus: Mapped[Campus | None] = relationship()
    members: Mapped[list["HangoutMember"]] = relationship(order_by="HangoutMember.joined_at", cascade="all, delete-orphan")
    __table_args__ = (CheckConstraint("capacity IS NULL OR capacity >= 2", name="capacity"),)


class HangoutMember(Base):
    __tablename__ = "hangout_members"
    hangout_id: Mapped[str] = fk("hangouts.id", primary_key=True, index=False)
    user_id: Mapped[str] = fk("users.id", primary_key=True)
    joined_at: Mapped[datetime] = now()
    user: Mapped[User] = relationship()


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    actor_id: Mapped[str] = fk("users.id")
    kind: Mapped[str] = mapped_column(String(24))
    target_id: Mapped[str] = mapped_column(String(32), default="")
    text: Mapped[str] = mapped_column(String(160), default="")
    created_at: Mapped[datetime] = now(index=True)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    actor: Mapped[User] = relationship(foreign_keys=[actor_id])


class QuizRound(Base):
    """Answers stay on the server until each question is answered."""

    __tablename__ = "quiz_rounds"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    questions: Mapped[list] = mapped_column(JSON)
    answers: Mapped[list] = mapped_column(JSON, default=list)
    score: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = now()
    asked_at: Mapped[datetime] = now()
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    user: Mapped[User] = relationship()


class BeatScore(Base):
    """Measured in the player's own browser, so it is shown only as a personal best."""

    __tablename__ = "beat_scores"
    user_id: Mapped[str] = fk("users.id", primary_key=True, index=False)
    track_id: Mapped[str] = fk("tracks.id", primary_key=True)
    best: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = now()
