import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent


class Server:
    def __init__(self, db, **env):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.p = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", str(self.port), "--log-level", "warning"], cwd=BACKEND,
                                  env={**os.environ, "DATABASE_URL": f"sqlite:///{db.as_posix()}", **env})

    def __enter__(self):
        for _ in range(100):
            try:
                self.call("GET", "/health")
                return self
            except (urllib.error.URLError, ConnectionError):
                time.sleep(0.15)
        raise AssertionError("server did not start")

    def __exit__(self, *_):
        self.p.terminate()
        self.p.wait(10)

    def call(self, method, path, body=None, cookie=""):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", "X-Musicly": "1", "Cookie": cookie})
        with urllib.request.urlopen(req, timeout=10) as r:
            self.cookie = (r.headers.get("Set-Cookie") or "").split(";")[0]
            return json.loads(r.read() or b"null")


def test_accounts_and_content_survive_a_restart(tmp_path):
    db = tmp_path / "m.db"
    with Server(db) as s:
        s.call("POST", "/api/auth/register", {"username": "stay", "email": "s@t.example", "password": "correct-horse-9", "display_name": "Stay"})
        cookie = s.cookie
        s.call("POST", "/api/posts", {"body": "Still here"}, cookie)
    with Server(db) as s:
        assert s.call("GET", "/api/posts", cookie=cookie)["items"][0]["body"] == "Still here"
        assert len(s.call("GET", "/api/tracks", cookie=cookie)["items"]) == 10  # the library is not added twice


def test_rate_limit(tmp_path):
    with Server(tmp_path / "r.db", RATE_LIMITS="true") as s:
        codes = []
        for _ in range(22):
            with pytest.raises(urllib.error.HTTPError) as e:
                s.call("POST", "/api/auth/login", {"login": "ghost", "password": "x"})
            codes.append(e.value.code)
    assert codes == [401] * 20 + [429] * 2


def test_demo_seed_never_touches_a_used_database(tmp_path):
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{(tmp_path / 'd.db').as_posix()}"}
    run = lambda: subprocess.run([sys.executable, "manage.py", "seed-demo"], cwd=BACKEND, env=env, capture_output=True, text=True).stdout  # noqa: E731
    assert "Demo people added" in run()
    assert "Nothing changed" in run()


def test_configured_streams(tmp_path):
    f = tmp_path / "s.json"
    f.write_text(json.dumps([{"name": "Ours", "stream_url": "https://radio.example.edu/a.mp3"}]))
    code = "from library import _configured_streams as c; print(c())"
    run = lambda: subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env={**os.environ, "STATIONS_FILE": str(f)}, capture_output=True, text=True).stdout  # noqa: E731
    assert "radio.example.edu" in run()
    f.write_text(json.dumps([{"name": "Bad", "stream_url": "javascript:alert(1)"}]))
    assert run().strip() == "[]"


@pytest.mark.filterwarnings("ignore:autogenerate skipping")
def test_models_match_the_migrations():
    from alembic.autogenerate import compare_metadata
    from alembic.runtime.migration import MigrationContext
    from sqlalchemy import text

    from database import Base, engine

    with engine.connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []
        names = {r[0] for r in conn.execute(text("SELECT name FROM sqlite_master WHERE type = 'index'"))}
    assert {"uq_users_username", "uq_users_email"} <= names
