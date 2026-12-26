"""Turns rows into API replies, and holds the privacy rules every router shares."""
from pathlib import Path

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session

from config import LIBRARY_DIR, settings
from errors import APIError, not_found
from models import (Comment, Favorite, Follow, Hangout, HangoutMember, Like, Notification, Playlist, PlaylistItem, Post,
                    Track, User)


def like(term: str) -> str:
    return "%" + term.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


# ---- who may see what
def follows(db: Session, a: str, b: str) -> bool:
    return db.scalar(select(Follow.accepted).where(Follow.follower_id == a, Follow.followee_id == b)) is True


def can_view(db: Session, viewer: User, owner: User) -> bool:
    return viewer.id == owner.id or not owner.is_private or follows(db, viewer.id, owner.id)


def _followed_by(viewer: User, column):
    return exists().where(Follow.follower_id == viewer.id, Follow.followee_id == column, Follow.accepted)


def visible_authors(viewer: User):
    """SQL condition on a joined User: their content may be shown to the viewer."""
    return or_(User.id == viewer.id, ~User.is_private, _followed_by(viewer, User.id))


def visible_posts(viewer: User):
    return and_(visible_authors(viewer), or_(~Post.followers_only, Post.author_id == viewer.id, _followed_by(viewer, Post.author_id)))


def visible_tracks(viewer: User):
    return or_(Track.is_public, Track.uploaded_by == viewer.id)


def get_track(db: Session, track_id: str, viewer: User) -> Track:
    t = db.get(Track, track_id)
    if t is None or not (t.is_public or t.uploaded_by == viewer.id):
        raise not_found("This track")
    return t


def get_user(db: Session, username: str) -> User:
    u = db.scalar(select(User).where(func.lower(User.username) == username.lower()))
    if u is None:
        raise not_found("This person")
    return u


def get_playlist(db: Session, playlist_id: str, viewer: User) -> Playlist:
    p = db.get(Playlist, playlist_id)
    if p is None or (p.owner_id != viewer.id and not (p.is_public and can_view(db, viewer, p.owner))):
        raise not_found("This playlist")
    return p


def own(row, owner_id: str, viewer: User, what: str):
    if owner_id != viewer.id:
        raise APIError(403, "forbidden", f"Only the person who made this {what} can change it.")
    return row


# ---- replies
def person(u: User) -> dict:
    return {"id": u.id, "username": u.username, "display_name": u.display_name, "avatar": f"/api/avatars/{u.avatar}" if u.avatar else None}


def me(u: User) -> dict:
    from schemas import Preferences

    known = {k: v for k, v in (u.preferences or {}).items() if k in Preferences.model_fields}
    return {**person(u), "email": u.email, "bio": u.bio, "campus": campus(u), "is_private": u.is_private,
            "messages_from": u.messages_from, "share_listening": u.share_listening,
            "preferences": Preferences(**known).model_dump(), "created_at": u.created_at}


def campus(u) -> dict | None:
    return {"id": u.campus.id, "name": u.campus.name} if u.campus else None


def track_path(t: Track) -> Path:
    return (LIBRARY_DIR if t.slug else settings.media_dir) / t.file


def tracks(db: Session, rows: list[Track], viewer: User) -> list[dict]:
    ids = [t.id for t in rows]
    favs = set(db.scalars(select(Favorite.track_id).where(Favorite.user_id == viewer.id, Favorite.track_id.in_(ids))))
    return [{
        "id": t.id, "title": t.title, "artist": t.artist, "album": t.album, "genre": t.genre, "mood": t.mood,
        "license": t.license, "duration_ms": t.duration_ms, "bpm": t.bpm, "peaks": t.peaks, "is_public": t.is_public,
        "is_mine": t.uploaded_by == viewer.id, "is_upload": t.slug is None, "is_favorite": t.id in favs,
        "available": track_path(t).is_file(), "audio_url": f"/api/tracks/{t.id}/audio"} for t in rows]


def track(db: Session, t: Track | None, viewer: User) -> dict | None:
    if t is None or not (t.is_public or t.uploaded_by == viewer.id):
        return None
    return tracks(db, [t], viewer)[0]


def playlists(db: Session, rows: list[Playlist], viewer: User) -> list[dict]:
    """Track counts cover only the tracks this viewer may open."""
    ids = [p.id for p in rows]
    stats = {pid: (n, ms) for pid, n, ms in db.execute(
        select(PlaylistItem.playlist_id, func.count(), func.sum(Track.duration_ms)).join(Track, Track.id == PlaylistItem.track_id)
        .where(PlaylistItem.playlist_id.in_(ids), visible_tracks(viewer)).group_by(PlaylistItem.playlist_id))}
    covers: dict[str, list] = {}
    for pid, tid, title, artist, peaks in db.execute(
            select(PlaylistItem.playlist_id, Track.id, Track.title, Track.artist, Track.peaks).join(Track, Track.id == PlaylistItem.track_id)
            .where(PlaylistItem.playlist_id.in_(ids), PlaylistItem.position < 4, visible_tracks(viewer)).order_by(PlaylistItem.position)):
        covers.setdefault(pid, []).append({"id": tid, "title": title, "artist": artist, "peaks": peaks})
    return [{"id": p.id, "name": p.name, "description": p.description, "is_public": p.is_public, "owner": person(p.owner),
             "is_mine": p.owner_id == viewer.id, "track_count": stats.get(p.id, (0, 0))[0], "duration_ms": stats.get(p.id, (0, 0))[1],
             "covers": covers.get(p.id, []), "updated_at": p.updated_at} for p in rows]


def posts(db: Session, rows: list[Post], viewer: User) -> list[dict]:
    ids = [p.id for p in rows]
    likes = dict(db.execute(select(Like.post_id, func.count()).where(Like.post_id.in_(ids)).group_by(Like.post_id)).all())
    comments = dict(db.execute(select(Comment.post_id, func.count()).where(Comment.post_id.in_(ids)).group_by(Comment.post_id)).all())
    mine = set(db.scalars(select(Like.post_id).where(Like.post_id.in_(ids), Like.user_id == viewer.id)))
    out = []
    for p in rows:
        pl = p.playlist
        if pl and not (pl.owner_id == viewer.id or (pl.is_public and can_view(db, viewer, pl.owner))):
            pl = None
        out.append({"id": p.id, "author": person(p.author), "body": p.body, "track": track(db, p.track, viewer),
                    "playlist": playlists(db, [pl], viewer)[0] if pl else None, "followers_only": p.followers_only,
                    "created_at": p.created_at, "edited_at": p.edited_at, "is_mine": p.author_id == viewer.id,
                    "likes": likes.get(p.id, 0), "liked": p.id in mine, "comments": comments.get(p.id, 0)})
    return out


def hangouts(db: Session, rows: list[Hangout], viewer: User) -> list[dict]:
    ids = [h.id for h in rows]
    counts = dict(db.execute(select(HangoutMember.hangout_id, func.count()).where(HangoutMember.hangout_id.in_(ids)).group_by(HangoutMember.hangout_id)).all())
    joined = set(db.scalars(select(HangoutMember.hangout_id).where(HangoutMember.hangout_id.in_(ids), HangoutMember.user_id == viewer.id)))
    return [{"id": h.id, "title": h.title, "description": h.description, "location": h.location, "starts_at": h.starts_at,
             "capacity": h.capacity, "campus": campus(h), "cancelled": h.cancelled_at is not None, "creator": person(h.creator),
             "is_mine": h.creator_id == viewer.id, "going": counts.get(h.id, 0), "joined": h.id in joined} for h in rows]


# ---- notifications
GROUPS = {"follow": "notify_follows", "follow_request": "notify_follows", "follow_accepted": "notify_follows", "like": "notify_posts",
          "comment": "notify_posts", "message": "notify_messages", "hangout_join": "notify_hangouts",
          "hangout_changed": "notify_hangouts", "hangout_cancelled": "notify_hangouts"}


def notify(db: Session, to: User, actor: User, kind: str, target_id: str = "", text: str = "") -> None:
    if to.id == actor.id or not (to.preferences or {}).get(GROUPS[kind], True):
        return
    # Repeats of the same unread event replace each other instead of piling up.
    for old in db.scalars(select(Notification).where(
            Notification.user_id == to.id, Notification.actor_id == actor.id, Notification.kind == kind,
            Notification.target_id == target_id, Notification.read_at.is_(None))):
        db.delete(old)
    db.add(Notification(user_id=to.id, actor_id=actor.id, kind=kind, target_id=target_id, text=text[:160]))
