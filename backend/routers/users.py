"""Profiles, avatars, following and people search."""
import io

from fastapi import APIRouter, Depends, Query, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session, joinedload

import views
from auth import RateLimit, current_user, current_user_id
from config import settings
from database import get_db, new_id
from errors import conflict, invalid, not_found
from models import Campus, Follow, Play, Playlist, Post, Track, User
from schemas import ProfileIn

router = APIRouter(tags=["People"])


@router.get("/campuses")
def campuses(_: User = Depends(current_user), db: Session = Depends(get_db)):
    """Campuses people can choose."""
    return [{"id": c.id, "name": c.name, "email_domain": c.email_domain} for c in db.scalars(select(Campus).order_by(Campus.name))]


@router.patch("/me")
def update_me(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Change your profile, privacy or preferences."""
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        if v is None and k != "campus_id":
            raise invalid(f"{k.replace('_', ' ')} cannot be empty.")
    if "username" in data and data["username"].lower() != user.username.lower() \
            and db.scalar(select(User.id).where(func.lower(User.username) == data["username"].lower())):
        raise conflict("That username is taken.", "username_taken")
    if data.get("campus_id") and data["campus_id"] != user.campus_id:
        c = db.get(Campus, data["campus_id"])
        if c is None:
            raise not_found("This campus")
        if c.email_domain and user.email.rsplit("@", 1)[-1] != c.email_domain.lower():
            raise invalid(f"{c.name} needs an account with an @{c.email_domain} email.", "campus_email")
    if data.get("is_private") is False and user.is_private:
        # Going public answers every waiting request.
        for f in db.scalars(select(Follow).where(Follow.followee_id == user.id, ~Follow.accepted)):
            f.accepted = True
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    db.refresh(user)
    return views.me(user)


@router.put("/me/avatar", dependencies=[Depends(RateLimit("avatar", 20, 600))])
def set_avatar(file: UploadFile, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The picture is decoded and re-encoded, which drops location data and anything hidden in the file."""
    raw = file.file.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise invalid("Choose a picture under 5 MB.")
    try:
        img = Image.open(io.BytesIO(raw), formats=("PNG", "JPEG", "WEBP"))
        if img.width * img.height > 40_000_000:
            raise invalid("That picture is too large. Choose a smaller one.")
        img = ImageOps.fit(ImageOps.exif_transpose(img).convert("RGB"), (320, 320))
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise invalid("Choose a PNG, JPEG or WebP picture.")
    settings.media_dir.mkdir(parents=True, exist_ok=True)
    name, old = f"a{new_id()}.webp", user.avatar
    img.save(settings.media_dir / name, "WEBP", quality=86)
    user.avatar = name
    db.commit()
    if old:
        (settings.media_dir / old).unlink(missing_ok=True)
    return views.me(user)


@router.delete("/me/avatar")
def remove_avatar(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Go back to initials."""
    old, user.avatar = user.avatar, ""
    db.commit()
    if old:
        (settings.media_dir / old).unlink(missing_ok=True)
    return views.me(user)


@router.get("/avatars/{name}")
def avatar(name: str, _: str = Depends(current_user_id)):
    """A profile picture."""
    path = settings.media_dir / name
    if not (name.startswith("a") and name.endswith(".webp") and name[1:-5].isalnum() and path.is_file()):
        raise not_found("This picture")
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "private, max-age=604800, immutable"})


def _cards(db: Session, rows: list[User], viewer: User) -> list[dict]:
    ids = [u.id for u in rows]
    mine = {f.followee_id: f.accepted for f in db.scalars(select(Follow).where(Follow.follower_id == viewer.id, Follow.followee_id.in_(ids)))}
    counts = dict(db.execute(select(Follow.followee_id, func.count()).where(Follow.followee_id.in_(ids), Follow.accepted).group_by(Follow.followee_id)).all())
    state = lambda u: "none" if u.id not in mine else "following" if mine[u.id] else "requested"  # noqa: E731
    return [{**views.person(u), "bio": u.bio, "campus": views.campus(u), "is_private": u.is_private, "is_me": u.id == viewer.id,
             "follow_state": state(u), "followers": counts.get(u.id, 0)} for u in rows]


@router.get("/users")
def find_people(q: str = "", campus: str | None = Query(None, description="a campus id, or 'mine'"),
                following: bool = False, page: int = Query(1, ge=1), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Search people, filtered by campus or by who you follow."""
    stmt = select(User).options(joinedload(User.campus)).where(User.id != user.id)
    if q.strip():
        t = views.like(q.removeprefix("@"))
        stmt = stmt.where(or_(User.username.ilike(t, escape="\\"), User.display_name.ilike(t, escape="\\")))
    if campus:
        stmt = stmt.where(User.campus_id == (user.campus_id if campus == "mine" else campus))
    if following:
        stmt = stmt.where(exists().where(Follow.follower_id == user.id, Follow.followee_id == User.id, Follow.accepted))
    rows = db.scalars(stmt.order_by(User.display_name, User.id).limit(25).offset((page - 1) * 24)).all()
    return {"items": _cards(db, rows[:24], user), "has_more": len(rows) > 24}


@router.get("/users/{username}")
def profile(username: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """A person's profile, with what you are allowed to see."""
    u = views.get_user(db, username)
    card = _cards(db, [u], user)[0]
    open_ = views.can_view(db, user, u)
    card |= {
        "can_view": open_, "joined": u.created_at,
        "following_count": db.scalar(select(func.count()).select_from(Follow).where(Follow.follower_id == u.id, Follow.accepted)),
        "follows_me": views.follows(db, u.id, user.id),
        "can_message": u.id != user.id and (u.messages_from == "everyone" or views.follows(db, u.id, user.id)),
        "last_listened": None, "playlists": [], "post_count": 0,
    }
    if open_:
        rows = db.scalars(select(Playlist).where(Playlist.owner_id == u.id, or_(Playlist.is_public, Playlist.owner_id == user.id))
                          .order_by(Playlist.updated_at.desc()).limit(24)).all()
        card["playlists"] = views.playlists(db, rows, user)
        card["post_count"] = db.scalar(select(func.count(Post.id)).join(Post.author).where(Post.author_id == u.id, views.visible_posts(user)))
        if u.share_listening or u.id == user.id:
            last = db.scalar(select(Play).where(Play.user_id == u.id).order_by(Play.created_at.desc()).limit(1))
            if last and (t := views.track(db, db.get(Track, last.track_id), user)):
                card["last_listened"] = {"track": t, "at": last.created_at}
    return card


@router.get("/users/{username}/{which}")
def connections(username: str, which: str, page: int = Query(1, ge=1), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Followers or following of a person. The last part is 'followers' or 'following'."""
    if which not in ("followers", "following"):
        raise not_found("This page")
    u = views.get_user(db, username)
    if not views.can_view(db, user, u):
        raise not_found("This list")
    mine, other = (Follow.followee_id, Follow.follower_id) if which == "followers" else (Follow.follower_id, Follow.followee_id)
    rows = db.scalars(select(User).join(Follow, and_(other == User.id, mine == u.id, Follow.accepted))
                      .order_by(Follow.created_at.desc()).limit(25).offset((page - 1) * 24)).all()
    return {"items": _cards(db, rows[:24], user), "has_more": len(rows) > 24}


@router.post("/users/{username}/follow", dependencies=[Depends(RateLimit("follow", 60, 60))])
def follow(username: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Follow someone, or ask to if their account is private."""
    u = views.get_user(db, username)
    if u.id == user.id:
        raise invalid("You cannot follow yourself.")
    if db.get(Follow, (user.id, u.id)) is None:
        db.add(Follow(follower_id=user.id, followee_id=u.id, accepted=not u.is_private))
        views.notify(db, u, user, "follow_request" if u.is_private else "follow", user.username)
        db.commit()
    return _cards(db, [u], user)[0]


@router.delete("/users/{username}/follow")
def unfollow(username: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Stop following, or withdraw a request."""
    u = views.get_user(db, username)
    if row := db.get(Follow, (user.id, u.id)):
        db.delete(row)
        db.commit()
    return _cards(db, [u], user)[0]


@router.get("/follow-requests")
def follow_requests(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """People waiting to follow you."""
    rows = db.scalars(select(User).join(Follow, Follow.follower_id == User.id).where(Follow.followee_id == user.id, ~Follow.accepted)
                      .order_by(Follow.created_at.desc()).limit(100)).all()
    return _cards(db, rows, user)


@router.post("/follow-requests/{username}/{answer}", status_code=204)
def answer_request(username: str, answer: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Accept or decline a request. The answer is 'accept' or 'decline'."""
    u = views.get_user(db, username)
    row = db.get(Follow, (u.id, user.id))
    if answer not in ("accept", "decline") or row is None or row.accepted:
        raise not_found("This request")
    if answer == "accept":
        row.accepted = True
        views.notify(db, u, user, "follow_accepted", user.username)
    else:
        db.delete(row)
    db.commit()


@router.delete("/followers/{username}", status_code=204)
def remove_follower(username: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Stop someone from following you."""
    if row := db.get(Follow, (views.get_user(db, username).id, user.id)):
        db.delete(row)
        db.commit()
