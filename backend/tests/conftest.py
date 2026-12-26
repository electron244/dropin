import os
import tempfile
from pathlib import Path

# Point at a throwaway database before the app is imported, so tests can never touch real accounts.
_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp.name, 'test.db').as_posix()}"
os.environ["RATE_LIMITS"] = "false"
os.environ["STATIONS_FILE"] = ""

import io  # noqa: E402
import wave  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from database import Base, write_session  # noqa: E402
from main import app  # noqa: E402

PASSWORD = "correct-horse-9"
KEEP = {"tracks", "stations"}


@pytest.fixture(scope="session")
def server():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture(autouse=True)
def clean(server):
    from sqlalchemy import text

    with write_session() as db:
        for t in reversed(Base.metadata.sorted_tables):
            if t.name not in KEEP:
                db.execute(t.delete())
        db.execute(text("DELETE FROM tracks WHERE slug IS NULL"))
        db.commit()


class Person:
    """A separate browser: its own cookies, the header the web app sends."""

    def __init__(self, username=None, server=None):
        self.c = TestClient(app, raise_server_exceptions=False, headers={"X-Musicly": "1"})
        self.username = username
        if username:
            self.id = self.post("/auth/register", {"username": username, "email": f"{username}@t.example", "password": PASSWORD, "display_name": username.title()})["id"]

    def call(self, method, path, expect=None, **kw):
        r = self.c.request(method, f"/api{path}", **kw)
        if expect is not None:
            assert r.status_code == expect, f"{method} {path}: {r.status_code} {r.text[:300]}"
        return r

    def _json(self, *a, **k):
        r = self.call(*a, **k)
        return r.json() if r.content else None

    def get(self, path, expect=200, **params):
        return self._json("GET", path, expect, params=params)

    def post(self, path, body=None, expect=201):
        return self._json("POST", path, expect, json=body)

    def put(self, path, body=None, expect=200):
        return self._json("PUT", path, expect, json=body)

    def patch(self, path, body, expect=200):
        return self._json("PATCH", path, expect, json=body)

    def delete(self, path, expect=204):
        return self._json("DELETE", path, expect)

    def upload(self, data, expect=201, **form):
        form = {"title": "Mine", "artist": "Me", "rights_confirmed": "true", **form}
        return self._json("POST", "/tracks", expect, files={"file": ("x.wav", data)}, data=form)


@pytest.fixture
def anon(server):
    return Person()


@pytest.fixture
def ana(server):
    return Person("ana")


@pytest.fixture
def ben(server):
    return Person("ben")


@pytest.fixture
def cy(server):
    return Person("cyd")


@pytest.fixture
def library(ana):
    return ana.get("/tracks")["items"]


def wav(seconds=2.0):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(b"\x10\x20" * int(8000 * seconds))
    return buf.getvalue()
