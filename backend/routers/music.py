"""Tracks, uploads, favourites, listening history, radio, trends and search."""
import json
import random
import time
from datetime import timedelta
from typing import Literal

import mutagen
from fastapi import APIRouter, Depends, Form, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

import views
from auth import RateLimit, current_user, current_user_id
from config import settings
from database import SessionLocal, get_db, new_id, utcnow
from errors import invalid, not_found
from models import Favorite, Hangout, Play, Playlist, PlaylistItem, Station, Track, User
from schemas import PlayIn

router = APIRouter(tags=["Music"])
MOODS = ("calm", "focus", "upbeat", "night")


@router.get("/tracks")
def list_tracks(q: str = "", genre: str = "", mood: str = "", mine: bool = False, sort: Literal["title", "newest"] = "title",
                page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=100),
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Search and filter tracks you can play."""
    stmt = select(Track).where(Track.uploaded_by == user.id if mine else views.visible_tracks(user))
    if q.strip():
        t = views.like(q)
        stmt = stmt.where(or_(Track.title.ilike(t, escape="\\"), Track.artist.ilike(t, escape="\\"), Track.album.ilike(t, escape="\\")))
    if genre:
        stmt = stmt.where(Track.genre == genre)
    if mood:
        stmt = stmt.where(Track.mood == mood)
    order = (Track.created_at.desc(), Track.id) if sort == "newest" else (func.lower(Track.title), Track.id)
    rows = db.scalars(stmt.order_by(*order).limit(page_size + 1).offset((page - 1) * page_size)).all()
    genres = db.scalars(select(Track.genre).where(views.visible_tracks(user), Track.genre != "").distinct().order_by(Track.genre)).all()
    return {"items": views.tracks(db, rows[:page_size], user), "has_more": len(rows) > page_size, "genres": genres}


@router.get("/tracks/recent")
def recent(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Tracks you listened to lately."""
    last = select(Play.track_id, func.max(Play.created_at).label("at")).where(Play.user_id == user.id).group_by(Play.track_id).subquery()
    rows = db.scalars(select(Track).join(last, last.c.track_id == Track.id).where(views.visible_tracks(user)).order_by(last.c.at.desc()).limit(12)).all()
    return views.tracks(db, rows, user)


@router.get("/favorites")
def favorites(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Your saved tracks, newest first."""
    rows = db.scalars(select(Track).join(Favorite, Favorite.track_id == Track.id).where(Favorite.user_id == user.id, views.visible_tracks(user))
                      .order_by(Favorite.created_at.desc())).all()
    return views.tracks(db, rows, user)


def _sniff(head: bytes) -> tuple[str, str] | None:
    if head[:3] == b"ID3" or (head[0] == 0xFF and head[1] & 0xE6 == 0xE2):
        return "mp3", "audio/mpeg"
    if head[:4] == b"OggS":
        return "ogg", "audio/ogg"
    if head[:4] == b"fLaC":
        return "flac", "audio/flac"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav", "audio/wav"
    if head[4:8] == b"ftyp" and head[8:11] in (b"M4A", b"mp4", b"iso"):
        return "m4a", "audio/mp4"
    return None


def clean_peaks(raw: str) -> list[int]:
    try:
        values = json.loads(raw or "[]")
        return [max(0, min(100, int(v))) for v in values][:200] if isinstance(values, list) else []
    except (ValueError, TypeError, OverflowError):
        return []


@router.post("/tracks", status_code=201, dependencies=[Depends(RateLimit("upload", 20, 3600))])
def upload(file: UploadFile, title: str = Form(min_length=1, max_length=120), artist: str = Form(min_length=1, max_length=120),
           genre: str = Form("", max_length=40), mood: str = Form("", max_length=20), is_public: bool = Form(False),
           rights_confirmed: bool = Form(False), peaks: str = Form("", max_length=2000),
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Upload a recording you have the rights to."""
    if not rights_confirmed:
        raise invalid("Confirm that you made this recording or have permission to share it.", "rights_needed")
    if not title.strip() or not artist.strip():
        raise invalid("Give the track a title and an artist.")
    if mood and mood not in MOODS:
        raise invalid("Choose a mood from the list.")
    limit = settings.max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise invalid(f"Choose a file under {settings.max_upload_mb} MB.")
    kind = _sniff(data[:16]) if len(data) > 1000 else None
    if kind is None:
        raise invalid("Choose an MP3, M4A, OGG, FLAC or WAV file.")
    settings.media_dir.mkdir(parents=True, exist_ok=True)
    name = f"t{new_id()}.{kind[0]}"
    path = settings.media_dir / name
    path.write_bytes(data)
    try:
        info = mutagen.File(path)
        seconds = info.info.length if info is not None else 0
    except Exception:  # mutagen raises many types for damaged files
        seconds = 0
    if not 1 <= seconds <= 3 * 3600:
        path.unlink(missing_ok=True)
        raise invalid("That file does not contain audio this app can read.")
    t = Track(title=title.strip(), artist=artist.strip(), genre=genre.strip(), mood=mood, license=f"Shared by @{user.username}, who confirmed the rights",
              file=name, mime=kind[1], duration_ms=round(seconds * 1000), peaks=clean_peaks(peaks), uploaded_by=user.id, is_public=is_public)
    db.add(t)
    try:
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return views.track(db, t, user)


@router.get("/tracks/{track_id}")
def read_track(track_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """One track."""
    return views.track(db, views.get_track(db, track_id, user), user)


@router.delete("/tracks/{track_id}", status_code=204)
def delete_track(track_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Delete your own upload and its file."""
    t = views.own(views.get_track(db, track_id, user), db.get(Track, track_id).uploaded_by, user, "track")
    path = views.track_path(t)
    db.delete(t)
    db.commit()
    path.unlink(missing_ok=True)


@router.get("/tracks/{track_id}/audio")
def audio(track_id: str, user_id: str = Depends(current_user_id)):
    """The audio file. Supports byte ranges, so seeking works."""
    with SessionLocal() as db:
        t = views.get_track(db, track_id, db.get(User, user_id))
        path, mime = views.track_path(t), t.mime
    if not path.is_file():
        raise not_found("The audio for this track")
    return FileResponse(path, media_type=mime, headers={"Cache-Control": "private, max-age=86400"})


@router.put("/tracks/{track_id}/favorite", status_code=204)
def add_favorite(track_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Save a track."""
    views.get_track(db, track_id, user)
    if db.get(Favorite, (user.id, track_id)) is None:
        db.add(Favorite(user_id=user.id, track_id=track_id))
        db.commit()


@router.delete("/tracks/{track_id}/favorite", status_code=204)
def remove_favorite(track_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Remove a saved track."""
    if row := db.get(Favorite, (user.id, track_id)):
        db.delete(row)
        db.commit()


@router.post("/tracks/{track_id}/plays")
def record_play(track_id: str, body: PlayIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Counts a real listen once. The server checks the length and ignores repeats that come too fast."""
    t = views.get_track(db, track_id, user)
    counted = body.listened_ms >= min(30_000, t.duration_ms // 2)
    if counted:
        last = db.scalar(select(func.max(Play.created_at)).where(Play.user_id == user.id, Play.track_id == t.id))
        counted = last is None or utcnow() - last > timedelta(milliseconds=t.duration_ms // 2)
    if counted:
        db.add(Play(user_id=user.id, track_id=t.id))
        db.commit()
    return {"counted": counted}


# ---- radio
def on_air(tracks: list[Track], at: float) -> tuple[int, int]:
    """Which track a looping station is playing at a moment, and how far in. Same answer for every listener."""
    ms = int(at * 1000) % sum(t.duration_ms for t in tracks)
    for i, t in enumerate(tracks):
        if ms < t.duration_ms:
            return i, ms
        ms -= t.duration_ms
    return 0, 0


@router.get("/radios")
def radios(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Every station, with what is on air now and next."""
    out = []
    library = {t.slug: t for t in db.scalars(select(Track).where(Track.slug.is_not(None))) if views.track_path(t).is_file()}
    for s in db.scalars(select(Station).order_by(Station.stream_url != "", Station.name)):
        item = {"id": s.id, "name": s.name, "description": s.description, "genre": s.genre, "stream_url": s.stream_url or None,
                "kind": "stream" if s.stream_url else "campus", "now": None, "available": bool(s.stream_url)}
        rows = [library[x] for x in s.track_slugs if x in library]
        if rows and not s.stream_url:
            i, offset = on_air(rows, time.time())
            item |= {"available": True, "now": {"track": views.track(db, rows[i], user), "offset_ms": offset,
                                                "next": views.track(db, rows[(i + 1) % len(rows)], user)}}
        out.append(item)
    return out


# ---- trends, companion, search
@router.get("/trends")
def trends(days: int = Query(7, ge=1, le=90), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Most played tracks and active playlists over a number of days."""
    since = utcnow() - timedelta(days=days)
    n, people = func.count(Play.id), func.count(func.distinct(Play.user_id))
    top = db.execute(select(Track, n, people).join(Play, Play.track_id == Track.id).where(Play.created_at > since, Track.is_public)
                     .group_by(Track.id).order_by(n.desc(), people.desc(), Track.title).limit(20)).all()
    shaped = views.tracks(db, [t for t, _, _ in top], user)
    saves = func.count(Favorite.track_id)
    lists = db.scalars(select(Playlist).join(Playlist.owner).join(PlaylistItem, PlaylistItem.playlist_id == Playlist.id)
                       .outerjoin(Favorite, Favorite.track_id == PlaylistItem.track_id)
                       .where(Playlist.is_public, views.visible_authors(user), Playlist.updated_at > since)
                       .group_by(Playlist.id).order_by(saves.desc(), Playlist.updated_at.desc()).limit(8)).all()
    return {"days": days, "tracks": [{"track": s, "plays": p, "listeners": q} for s, (_, p, q) in zip(shaped, top)],
            "playlists": views.playlists(db, lists, user)}


@router.get("/companion")
def companion(mood: Literal["calm", "focus", "upbeat", "night"], user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Builds a queue by mood: favourites first, then tracks not played lately. Plain rules, no AI."""
    rows = list(db.scalars(select(Track).where(views.visible_tracks(user), Track.mood == mood)))
    favs = set(db.scalars(select(Favorite.track_id).where(Favorite.user_id == user.id)))
    recent_ids = set(db.scalars(select(Play.track_id).where(Play.user_id == user.id, Play.created_at > utcnow() - timedelta(hours=6))))
    random.shuffle(rows)
    rows.sort(key=lambda t: (t.id in recent_ids, t.id not in favs))
    return {"mood": mood, "tracks": [t for t in views.tracks(db, rows[:20], user) if t["available"]]}


@router.get("/search")
def search(q: str = Query(min_length=1, max_length=80), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Find tracks, people, playlists and hangouts at once."""
    from routers.hangouts import visible_hangouts

    t = views.like(q.removeprefix("@"))
    tracks = db.scalars(select(Track).where(views.visible_tracks(user), or_(Track.title.ilike(t, escape="\\"), Track.artist.ilike(t, escape="\\"),
                                                                            Track.genre.ilike(t, escape="\\"))).order_by(Track.title).limit(8)).all()
    people = db.scalars(select(User).where(or_(User.username.ilike(t, escape="\\"), User.display_name.ilike(t, escape="\\"))).order_by(User.display_name).limit(6)).all()
    lists = db.scalars(select(Playlist).join(Playlist.owner).options(joinedload(Playlist.owner)).where(
        Playlist.name.ilike(t, escape="\\"), or_(Playlist.owner_id == user.id, Playlist.is_public & views.visible_authors(user))).limit(6)).all()
    events = db.scalars(select(Hangout).where(visible_hangouts(user), Hangout.title.ilike(t, escape="\\"), Hangout.starts_at > utcnow(),
                                              Hangout.cancelled_at.is_(None)).order_by(Hangout.starts_at).limit(5)).all()
    return {"tracks": views.tracks(db, tracks, user), "people": [views.person(u) for u in people],
            "playlists": views.playlists(db, lists, user), "hangouts": views.hangouts(db, events, user)}
