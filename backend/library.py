"""Adds the bundled music and stations to the database. Only adds or updates; never removes."""
import json
import logging
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from config import BACKEND_DIR, LIBRARY_DIR, settings
from models import Station, Track

log = logging.getLogger("uvicorn.error")


def sync_library(db: Session) -> None:
    data = json.loads((LIBRARY_DIR / "library.json").read_text(encoding="utf-8"))
    have = {t.slug: t for t in db.scalars(select(Track).where(Track.slug.is_not(None)))}
    for item in data["tracks"]:
        t = have.get(item["slug"]) or Track(slug=item["slug"])
        for k, v in item.items():
            setattr(t, k, v)
        t.license, t.mime = data["license"], "audio/mpeg"
        db.add(t)
    stations = {s["slug"]: s for s in data["stations"]}
    for n, s in enumerate(_configured_streams()):
        stations[f"stream-{n}"] = {**s, "slug": f"stream-{n}"}
    known = {s.slug: s for s in db.scalars(select(Station))}
    for slug, item in stations.items():
        s = known.get(slug) or Station(slug=slug)
        for k, v in item.items():
            setattr(s, k, v)
        db.add(s)
    for slug, s in known.items():
        if slug.startswith("stream-") and slug not in stations:
            db.delete(s)
    db.commit()


def _configured_streams() -> list[dict]:
    if not settings.stations_file:
        return []
    path = Path(settings.stations_file)
    path = path if path.is_absolute() else BACKEND_DIR / path
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        out = []
        for r in rows:
            if urlsplit(r["stream_url"]).scheme not in ("https", "http"):
                raise ValueError(f"{r['name']}: stream_url must start with http:// or https://")
            out.append({"name": r["name"][:80], "description": r.get("description", "")[:200], "genre": r.get("genre", "")[:40], "stream_url": r["stream_url"]})
        return out
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.error("STATIONS_FILE was ignored: %s", e)
        return []
