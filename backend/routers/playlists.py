"""Playlists and their order."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import views
from auth import current_user
from database import get_db, utcnow
from errors import conflict, invalid, not_found
from models import Playlist, PlaylistItem, User
from schemas import OrderIn, PlaylistIn, TrackRef

router = APIRouter(prefix="/playlists", tags=["Playlists"])


def _detail(db: Session, p: Playlist, user: User) -> dict:
    shown = [i.track for i in p.items if i.track.is_public or i.track.uploaded_by == user.id]
    return {**views.playlists(db, [p], user)[0], "tracks": views.tracks(db, shown, user), "hidden_tracks": len(p.items) - len(shown)}


def _mine(db: Session, playlist_id: str, user: User) -> Playlist:
    p = views.get_playlist(db, playlist_id, user)
    return views.own(p, p.owner_id, user, "playlist")


@router.get("")
def my_playlists(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Your playlists, latest change first."""
    return views.playlists(db, db.scalars(select(Playlist).where(Playlist.owner_id == user.id).order_by(Playlist.updated_at.desc())).all(), user)


@router.post("", status_code=201)
def create(body: PlaylistIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Create a playlist."""
    if db.scalar(select(func.count(Playlist.id)).where(Playlist.owner_id == user.id)) >= 200:
        raise conflict("You have reached 200 playlists.")
    p = Playlist(owner_id=user.id, **body.model_dump())
    db.add(p)
    db.commit()
    return _detail(db, p, user)


@router.get("/{playlist_id}")
def read(playlist_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """A playlist and its tracks."""
    return _detail(db, views.get_playlist(db, playlist_id, user), user)


@router.put("/{playlist_id}")
def update(playlist_id: str, body: PlaylistIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Change the name, description or visibility."""
    p = _mine(db, playlist_id, user)
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    p.updated_at = utcnow()
    db.commit()
    return _detail(db, p, user)


@router.delete("/{playlist_id}", status_code=204)
def delete(playlist_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Delete your playlist. Its tracks stay."""
    db.delete(_mine(db, playlist_id, user))
    db.commit()


@router.post("/{playlist_id}/tracks", status_code=201)
def add_track(playlist_id: str, body: TrackRef, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Add a track. Refused if it is already there."""
    p = _mine(db, playlist_id, user)
    t = views.get_track(db, body.track_id, user)
    if any(i.track_id == t.id for i in p.items):
        raise conflict(f"{t.title} is already in {p.name}.", "already_added")
    if len(p.items) >= 500:
        raise conflict("A playlist holds up to 500 tracks.")
    p.items.append(PlaylistItem(track_id=t.id, position=len(p.items)))
    p.updated_at = utcnow()
    db.commit()
    db.refresh(p)
    return _detail(db, p, user)


@router.delete("/{playlist_id}/tracks/{track_id}")
def remove_track(playlist_id: str, track_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Take a track out."""
    p = _mine(db, playlist_id, user)
    item = next((i for i in p.items if i.track_id == track_id), None)
    if item is None:
        raise not_found("This track in the playlist")
    p.items.remove(item)
    for n, i in enumerate(p.items):
        i.position = n
    p.updated_at = utcnow()
    db.commit()
    return _detail(db, p, user)


@router.put("/{playlist_id}/order")
def reorder(playlist_id: str, body: OrderIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Save a new track order."""
    p = _mine(db, playlist_id, user)
    by_track = {i.track_id: i for i in p.items}
    if len(body.track_ids) != len(set(body.track_ids)) or set(body.track_ids) - set(by_track):
        raise invalid("The new order must list this playlist's tracks once each.")
    if len(body.track_ids) != len(by_track):
        raise conflict("This playlist changed somewhere else. Reload it and try again.", "stale_order")
    for n, tid in enumerate(body.track_ids):
        by_track[tid].position = n
    p.updated_at = utcnow()
    db.commit()
    db.refresh(p)
    return _detail(db, p, user)
