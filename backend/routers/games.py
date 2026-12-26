"""Name That Track is scored here, on the server. Tap the Beat reports a personal best."""
import random

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import views
from auth import RateLimit, current_user, current_user_id
from database import SessionLocal, get_db, utcnow
from errors import conflict, invalid, not_found
from models import BeatScore, QuizRound, Track, User
from schemas import BeatIn, QuizAnswerIn

router = APIRouter(prefix="/games", tags=["Games"])
QUESTIONS = 5


def _public(r: QuizRound) -> dict:
    """Never includes the right answer of a question that is still open."""
    n = len(r.answers)
    done = n >= len(r.questions)
    return {"id": r.id, "question": None if done else n, "total": len(r.questions), "score": r.score, "finished": done,
            "options": None if done else r.questions[n]["options"], "start_ms": None if done else r.questions[n]["start_ms"],
            "clip_url": None if done else f"/api/games/quiz/{r.id}/{n}/clip",
            "history": [{"options": q["options"], "right": q["right"], "choice": a["choice"], "points": a["points"]} for q, a in zip(r.questions, r.answers)]}


@router.post("/quiz", status_code=201, dependencies=[Depends(RateLimit("quiz", 20, 300))])
def start(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Start a round of Name That Track."""
    pool = [t for t in db.scalars(select(Track).where(Track.is_public)) if views.track_path(t).is_file()]
    if len({t.title for t in pool}) < 4:
        raise conflict("The library needs at least four playable public tracks for this game.")
    rng = random.SystemRandom()
    questions = []
    for t in rng.sample(pool, min(QUESTIONS, len(pool))):
        others = rng.sample(sorted({x.title for x in pool} - {t.title}), 3)
        options = [t.title, *others]
        rng.shuffle(options)
        questions.append({"track_id": t.id, "options": options, "right": options.index(t.title),
                          "start_ms": rng.randint(0, max(0, t.duration_ms - 15_000))})
    r = QuizRound(user_id=user.id, questions=questions, answers=[])
    db.add(r)
    db.commit()
    return _public(r)


@router.get("/quiz/leaders")
def leaders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Best Name That Track scores."""
    best = func.max(QuizRound.score)
    rows = db.execute(select(User, best).join(QuizRound, QuizRound.user_id == User.id).where(QuizRound.finished_at.is_not(None), views.visible_authors(user))
                      .group_by(User.id).order_by(best.desc(), User.display_name).limit(10)).all()
    return [{"person": views.person(u), "score": s} for u, s in rows]


@router.get("/quiz/{round_id}/{n}/clip")
def clip(round_id: str, n: int, user_id: str = Depends(current_user_id)):
    """The audio under a neutral address, so the track's identity is not in the link."""
    with SessionLocal() as db:
        r = db.get(QuizRound, round_id)
        if r is None or r.user_id != user_id or n != len(r.answers) or n >= len(r.questions):
            raise not_found("This clip")
        t = db.get(Track, r.questions[n]["track_id"])
        path, mime = (views.track_path(t), t.mime) if t else (None, None)
    if path is None or not path.is_file():
        raise not_found("The audio for this question")
    return FileResponse(path, media_type=mime, headers={"Cache-Control": "no-store"})


@router.post("/quiz/{round_id}/answer")
def answer(round_id: str, body: QuizAnswerIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """100 points for a right answer, falling to 40 as time passes. Time is measured on the server."""
    r = db.get(QuizRound, round_id)
    if r is None or r.user_id != user.id:
        raise not_found("This round")
    if len(r.answers) >= len(r.questions):
        raise conflict("This round is finished.")
    q = r.questions[len(r.answers)]
    seconds = (utcnow() - r.asked_at).total_seconds()
    points = max(40, round(100 - max(0, seconds - 3) * 4)) if body.choice == q["right"] else 0
    r.answers = [*r.answers, {"choice": body.choice, "points": points}]
    r.score += points
    r.asked_at = utcnow()
    if len(r.answers) >= len(r.questions):
        r.finished_at = utcnow()
    db.commit()
    return _public(r)


@router.get("/beat")
def beat_tracks(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Tracks for Tap the Beat, with your best scores."""
    rows = db.scalars(select(Track).where(Track.is_public, Track.bpm.is_not(None)).order_by(Track.bpm, Track.title)).all()
    best = dict(db.execute(select(BeatScore.track_id, BeatScore.best).where(BeatScore.user_id == user.id)).all())
    return [{"track": t, "best": best.get(t["id"])} for t in views.tracks(db, rows, user)]


@router.post("/beat")
def save_beat(body: BeatIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Save a Tap the Beat score if it is your best."""
    if views.get_track(db, body.track_id, user).bpm is None:
        raise invalid("This track has no beat grid.")
    row = db.get(BeatScore, (user.id, body.track_id))
    is_best = row is None or body.score > row.best
    if row is None:
        row = BeatScore(user_id=user.id, track_id=body.track_id, best=body.score)
        db.add(row)
    elif is_best:
        row.best, row.updated_at = body.score, utcnow()
    db.commit()
    return {"best": row.best, "is_best": is_best}
