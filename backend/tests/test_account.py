import io

from PIL import Image

from auth import COOKIE
from database import write_session
from models import AuthSession, Campus, User

from .conftest import PASSWORD, Person, wav


def test_register_login_logout(ana, anon):
    assert ana.get("/auth/me")["username"] == "ana"
    anon.post("/auth/login", {"login": "ANA@t.example", "password": PASSWORD}, 200)
    anon.post("/auth/logout", expect=204)
    anon.get("/auth/me", 401)
    ana.get("/auth/me")  # the other browser stays signed in


def test_cookie_is_http_only_and_nothing_is_stored_in_plain_text(anon, ana):
    r = anon.call("POST", "/auth/login", 200, json={"login": "ana", "password": PASSWORD})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    with write_session() as db:
        assert db.query(User).one().password_hash.startswith("$argon2id$")
        assert ana.c.cookies[COOKIE] not in [s.token_hash for s in db.query(AuthSession)]


def test_names_and_emails_are_unique_ignoring_case(ana, anon):
    base = {"username": "other", "email": "o@t.example", "password": PASSWORD, "display_name": "O"}
    assert anon.post("/auth/register", {**base, "username": "ANA"}, 409)["error"]["code"] == "username_taken"
    assert anon.post("/auth/register", {**base, "email": "Ana@T.example"}, 409)["error"]["code"] == "email_taken"
    for bad in ({"username": "a b"}, {"username": "me"}, {"email": "nope"}, {"password": "short"}, {"password": "aaaaaaaaaaaa"}, {"display_name": " "}):
        anon.post("/auth/register", {**base, **bad}, 422)


def test_wrong_logins_look_alike_and_lock(ana, anon):
    a = anon.post("/auth/login", {"login": "ana", "password": "x"}, 401)
    assert a == anon.post("/auth/login", {"login": "ghost", "password": "x"}, 401)
    for _ in range(7):
        anon.post("/auth/login", {"login": "ana", "password": "x"}, 401)
    anon.post("/auth/login", {"login": "ana", "password": PASSWORD}, 429)


def test_every_route_needs_a_session(anon):
    from main import app

    public = {"/api/auth/register", "/api/auth/login", "/api/auth/logout"}
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path.startswith("/api") and path not in public:
            for m in methods:
                r = anon.call(m.upper(), path.removeprefix("/api").replace("{n}", "0").replace("{", "").replace("}", ""), json={} if m != "get" else None)
                assert r.status_code == 401, (m, path, r.status_code)
                checked += 1
    assert checked > 60


def test_requests_from_other_sites_are_refused(ana):
    r = ana.c.post("/api/playlists", json={"name": "x"}, headers={"X-Musicly": ""})
    assert r.status_code == 403


def test_profile_edits_are_only_for_yourself(ana, ben):
    out = ana.patch("/me", {"display_name": "Ana A", "bio": "hi", "username": "ana2", "preferences": {"theme": "light"}})
    assert out["username"] == "ana2" and out["preferences"]["theme"] == "light" and out["preferences"]["notify_posts"] is True
    ben.patch("/me", {"username": "ANA2"}, 409)
    ben.patch("/me", {"id": ana.id}, 422)
    ben.patch("/me", {"email": "x@y.example"}, 422)
    assert "email" not in ben.get("/users/ana2")


def test_password_change_signs_out_other_devices(ana, anon):
    anon.post("/auth/login", {"login": "ana", "password": PASSWORD}, 200)
    ana.post("/auth/password", {"current_password": "wrong", "new_password": "another-one-10"}, 422)
    ana.post("/auth/password", {"current_password": PASSWORD, "new_password": "another-one-10"}, 204)
    ana.get("/auth/me")
    anon.get("/auth/me", 401)


def test_avatar_is_checked_and_re_encoded(ana, ben):
    buf = io.BytesIO()
    Image.new("RGB", (900, 500), "red").save(buf, "PNG")
    url = ana.call("PUT", "/me/avatar", 200, files={"file": ("a.png", buf.getvalue())}).json()["avatar"]
    r = ben.c.get(url)
    assert r.headers["content-type"] == "image/webp" and Image.open(io.BytesIO(r.content)).size == (320, 320)
    for bad in (b"<svg onload=alert(1)>", b"\x89PNG\r\n\x1a\nbroken", b""):
        ana.call("PUT", "/me/avatar", 422, files={"file": ("a.png", bad)})
    ben.get("/avatars/..%2Ftest.db", 404)
    assert ana.delete("/me/avatar", 200)["avatar"] is None
    assert ben.c.get(url).status_code == 404


def test_campus_with_a_domain_needs_a_matching_email(ana):
    with write_session() as db:
        db.add_all([Campus(id="open", name="Open"), Campus(id="closed", name="Closed", email_domain="closed.example"), Campus(id="ours", name="Ours", email_domain="t.example")])
        db.commit()
    ana.patch("/me", {"campus_id": "closed"}, 422)
    ana.patch("/me", {"campus_id": "nowhere"}, 404)
    assert ana.patch("/me", {"campus_id": "ours"})["campus"]["name"] == "Ours"
    assert ana.patch("/me", {"campus_id": None})["campus"] is None


def test_private_accounts_and_follow_requests(ana, ben, cy):
    ana.patch("/me", {"is_private": True})
    p = ana.post("/posts", {"body": "secret"})
    ana.post("/playlists", {"name": "Hidden from ben"})
    assert ben.post("/users/ana/follow", expect=200)["follow_state"] == "requested"
    assert ben.get("/users/ana")["can_view"] is False and ben.get("/users/ana")["playlists"] == []
    ben.get(f"/posts/{p['id']}", 404)
    ben.get("/users/ana/followers", 404)
    assert [u["username"] for u in ana.get("/follow-requests")] == ["ben"]
    cy.post("/follow-requests/ben/accept", expect=404)
    ana.post("/follow-requests/ben/accept", expect=204)
    ben.get(f"/posts/{p['id']}")
    assert len(ben.get("/users/ana")["playlists"]) == 1
    ana.delete("/followers/ben")
    ben.get(f"/posts/{p['id']}", 404)
    ben.post("/users/ben/follow", expect=422)


def test_people_search(ana, ben, cy):
    assert [u["username"] for u in ana.get("/users", q="@be")["items"]] == ["ben"]
    assert ana.get("/users", q="_")["items"] == []
    ana.post("/users/cyd/follow", expect=200)
    assert [u["username"] for u in ana.get("/users", following=True)["items"]] == ["cyd"]


def test_deleting_an_account_removes_its_data_and_files(ana, ben):
    t = ana.upload(wav(), is_public="true")
    p = ana.post("/posts", {"body": "bye"})
    c = ben.post("/chats/with/ana", expect=200)
    ana.post("/auth/delete-account", {"password": "wrong"}, 422)
    ana.post("/auth/delete-account", {"password": PASSWORD}, 204)
    ana.get("/auth/me", 401)
    ben.get("/users/ana", 404)
    ben.get(f"/posts/{p['id']}", 404)
    ben.get(f"/tracks/{t['id']}", 404)
    ben.post(f"/chats/{c['id']}/messages", {"body": "hello?", "client_key": "key-000001"}, 409)
    Person("ana")  # the name is free again
