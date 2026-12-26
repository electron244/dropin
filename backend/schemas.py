"""Request shapes. Responses are built in views.py."""
import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator


def Text(max_length: int, min_length: int = 0):
    return Annotated[str, StringConstraints(strip_whitespace=True, max_length=max_length, min_length=min_length)]


def _password(v: str) -> str:
    if len(set(v)) < 5:
        raise ValueError("Use a less repetitive password.")
    return v


NewPassword = Annotated[str, StringConstraints(min_length=10, max_length=128), AfterValidator(_password)]
OldPassword = Annotated[str, StringConstraints(max_length=128)]
RESERVED = {"me", "admin", "musicly", "api", "settings", "support"}


class In(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _username(v: str) -> str:
    v = v.strip()
    if not re.fullmatch(r"[A-Za-z0-9_]{3,24}", v):
        raise ValueError("Use 3 to 24 letters, numbers or underscores.")
    if v.lower() in RESERVED:
        raise ValueError("This username is reserved.")
    return v


Username = Annotated[str, AfterValidator(_username)]


class RegisterIn(In):
    username: Username
    email: EmailStr
    password: NewPassword
    display_name: Text(60, 1)


class LoginIn(In):
    login: Text(254, 1)  # username or email
    password: OldPassword


class PasswordIn(In):
    current_password: OldPassword
    new_password: NewPassword


class DeleteAccountIn(In):
    password: OldPassword


class Preferences(In):
    theme: Literal["dark", "light"] = "dark"
    keep_playing: bool = True  # continue with similar tracks when the queue ends
    notify_follows: bool = True
    notify_posts: bool = True
    notify_messages: bool = True
    notify_hangouts: bool = True


class ProfileIn(In):
    username: Username | None = None
    display_name: Text(60, 1) | None = None
    bio: Text(300) | None = None
    campus_id: str | None = None
    is_private: bool | None = None
    messages_from: Literal["everyone", "following"] | None = None
    share_listening: bool | None = None
    preferences: Preferences | None = None


class PlaylistIn(In):
    name: Text(80, 1)
    description: Text(300) = ""
    is_public: bool = True


class TrackRef(In):
    track_id: str


class OrderIn(In):
    track_ids: Annotated[list[str], Field(max_length=500)]


class PlayIn(In):
    listened_ms: Annotated[int, Field(ge=0, le=36_000_000)]


class PostIn(In):
    body: Text(600) = ""
    track_id: str | None = None
    playlist_id: str | None = None
    followers_only: bool = False


class PostEdit(In):
    body: Text(600)
    followers_only: bool = False


class CommentIn(In):
    body: Text(400, 1)


class MessageIn(In):
    body: Text(2000) = ""
    track_id: str | None = None
    client_key: Annotated[str, StringConstraints(min_length=8, max_length=64)]


class ReadIn(In):
    seq: Annotated[int, Field(ge=0)]


class HangoutIn(In):
    title: Text(100, 3)
    description: Text(800) = ""
    location: Text(160, 2)
    starts_at: datetime
    capacity: Annotated[int, Field(ge=2, le=1000)] | None = None
    campus_only: bool = False

    @field_validator("starts_at")
    @classmethod
    def _aware(cls, v: datetime):
        if v.tzinfo is None:
            raise ValueError("Include a time zone offset.")
        return v


class QuizAnswerIn(In):
    choice: Annotated[int, Field(ge=0, le=3)]


class BeatIn(In):
    track_id: str
    score: Annotated[int, Field(ge=0, le=100)]
