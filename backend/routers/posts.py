"""VibeBoard: posts, likes and comments."""
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, exists, or_, select
from sqlalchemy.orm import Session, joinedload

import views
from auth import RateLimit, current_user
from database import get_db, utcnow
from errors import APIError, invalid, not_found
from models import Comment, Follow, Like, Post, User
from schemas import CommentIn, PostEdit, PostIn

router = APIRouter(prefix="/posts", tags=["VibeBoard"])
PAGE = 15


def _get(db: Session, post_id: str, user: User) -> Post:
    p = db.scalar(select(Post).join(Post.author).where(Post.id == post_id, views.visible_posts(user)))
    if p is None:
        raise not_found("This post")
    return p


@router.get("")
def feed(scope: Literal["everyone", "following", "campus"] = "everyone", author: str | None = None, before: datetime | None = None,
         before_id: str = "", user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Posts you may see, newest first, in pages."""
    stmt = select(Post).join(Post.author).options(joinedload(Post.author), joinedload(Post.track)).where(views.visible_posts(user))
    if author:
        stmt = stmt.where(Post.author_id == views.get_user(db, author).id)
    elif scope == "following":
        stmt = stmt.where(or_(Post.author_id == user.id, exists().where(Follow.follower_id == user.id, Follow.followee_id == Post.author_id, Follow.accepted)))
    elif scope == "campus":
        if not user.campus_id:
            return {"items": [], "next": None}
        stmt = stmt.where(User.campus_id == user.campus_id)
    if before:
        if before.tzinfo is None:
            raise invalid("Include a time zone offset.")
        stmt = stmt.where(or_(Post.created_at < before, and_(Post.created_at == before, Post.id < before_id)))
    rows = db.scalars(stmt.order_by(Post.created_at.desc(), Post.id.desc()).limit(PAGE + 1)).all()
    page = rows[:PAGE]
    return {"items": views.posts(db, page, user),
            "next": {"before": page[-1].created_at, "before_id": page[-1].id} if len(rows) > PAGE else None}


@router.post("", status_code=201, dependencies=[Depends(RateLimit("post", 12, 60))])
def create(body: PostIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Post text, a track or a playlist."""
    if body.track_id and body.playlist_id:
        raise invalid("Share either a track or a playlist.")
    if not (body.body or body.track_id or body.playlist_id):
        raise invalid("Write something, or attach a track or playlist.")
    if body.track_id and not views.get_track(db, body.track_id, user).is_public:
        raise invalid("Make this track public before sharing it.")
    if body.playlist_id and not views.get_playlist(db, body.playlist_id, user).is_public:
        raise invalid("Make this playlist public before sharing it.")
    p = Post(author_id=user.id, **body.model_dump())
    db.add(p)
    db.commit()
    return views.posts(db, [p], user)[0]


@router.get("/{post_id}")
def read(post_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """One post."""
    return views.posts(db, [_get(db, post_id, user)], user)[0]


@router.patch("/{post_id}")
def edit(post_id: str, body: PostEdit, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Edit your own post."""
    p = _get(db, post_id, user)
    views.own(p, p.author_id, user, "post")
    if not (body.body or p.track_id or p.playlist_id):
        raise invalid("A post cannot be empty.")
    p.body, p.followers_only, p.edited_at = body.body, body.followers_only, utcnow()
    db.commit()
    return views.posts(db, [p], user)[0]


@router.delete("/{post_id}", status_code=204)
def delete(post_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Delete your own post."""
    p = _get(db, post_id, user)
    db.delete(views.own(p, p.author_id, user, "post"))
    db.commit()


@router.put("/{post_id}/like")
def add_like(post_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Like a post."""
    p = _get(db, post_id, user)
    if db.get(Like, (p.id, user.id)) is None:
        db.add(Like(post_id=p.id, user_id=user.id))
        views.notify(db, p.author, user, "like", p.id, p.body)
        db.commit()
    return views.posts(db, [p], user)[0]


@router.delete("/{post_id}/like")
def remove_like(post_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Take a like back."""
    p = _get(db, post_id, user)
    if row := db.get(Like, (p.id, user.id)):
        db.delete(row)
        db.commit()
    return views.posts(db, [p], user)[0]


def _comment(c: Comment, post: Post, user: User) -> dict:
    return {"id": c.id, "author": views.person(c.author), "body": c.body, "created_at": c.created_at,
            "can_delete": user.id in (c.author_id, post.author_id)}


@router.get("/{post_id}/comments")
def comments(post_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Comments on a post, oldest first."""
    p = _get(db, post_id, user)
    rows = db.scalars(select(Comment).options(joinedload(Comment.author)).where(Comment.post_id == p.id).order_by(Comment.created_at).limit(300))
    return [_comment(c, p, user) for c in rows]


@router.post("/{post_id}/comments", status_code=201, dependencies=[Depends(RateLimit("comment", 20, 60))])
def add_comment(post_id: str, body: CommentIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Comment on a post."""
    p = _get(db, post_id, user)
    c = Comment(post_id=p.id, author_id=user.id, body=body.body)
    db.add(c)
    views.notify(db, p.author, user, "comment", p.id, body.body)
    db.commit()
    return _comment(c, p, user)


@router.delete("/{post_id}/comments/{comment_id}", status_code=204)
def delete_comment(post_id: str, comment_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Delete your comment, or one on your post."""
    p, c = _get(db, post_id, user), db.get(Comment, comment_id)
    if c is None or c.post_id != p.id:
        raise not_found("This comment")
    if user.id not in (c.author_id, p.author_id):
        raise APIError(403, "forbidden", "You can only remove your own comments, or comments on your posts.")
    db.delete(c)
    db.commit()
