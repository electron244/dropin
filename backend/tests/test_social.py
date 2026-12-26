from datetime import datetime, timedelta, timezone

from database import write_session
from models import Campus, User

from .conftest import wav


def soon(**kw):
    return (datetime.now(timezone.utc) + timedelta(**(kw or {"days": 1}))).isoformat()


def test_posts(ana, ben, library):
    ana.post("/posts", {"body": "  "}, 422)
    p = ana.post("/posts", {"body": "Listen", "track_id": library[0]["id"]})
    assert ben.get("/posts")["items"][0]["track"]["title"] == library[0]["title"]
    ben.patch(f"/posts/{p['id']}", {"body": "hacked"}, 403)
    ben.delete(f"/posts/{p['id']}", 403)
    e = ana.patch(f"/posts/{p['id']}", {"body": "Edited"})
    assert e["body"] == "Edited" and e["edited_at"]
    ana.delete(f"/posts/{p['id']}")
    ben.get(f"/posts/{p['id']}", 404)


def test_private_things_cannot_be_shared_by_accident(ana):
    t = ana.upload(wav())
    pl = ana.post("/playlists", {"name": "P", "is_public": False})
    ana.post("/posts", {"track_id": t["id"]}, 422)
    ana.post("/posts", {"playlist_id": pl["id"]}, 422)


def test_likes_and_comments(ana, ben, cy):
    p = ana.post("/posts", {"body": "Hello"})
    ben.put(f"/posts/{p['id']}/like")
    out = ben.put(f"/posts/{p['id']}/like")
    assert out["likes"] == 1 and out["liked"] and ana.get(f"/posts/{p['id']}")["liked"] is False
    c = ben.post(f"/posts/{p['id']}/comments", {"body": "Hi"})
    cy.delete(f"/posts/{p['id']}/comments/{c['id']}", 403)
    ana.delete(f"/posts/{p['id']}/comments/{c['id']}")  # the author can tidy their own post
    assert ben.delete(f"/posts/{p['id']}/like", 200)["likes"] == 0


def test_followers_only_posts(ana, ben):
    p = ana.post("/posts", {"body": "Inner circle", "followers_only": True})
    ben.get(f"/posts/{p['id']}", 404)
    ben.put(f"/posts/{p['id']}/like", expect=404)
    ben.get(f"/posts/{p['id']}/comments", 404)
    ben.post("/users/ana/follow", expect=200)
    ben.get(f"/posts/{p['id']}")


def test_feed_pages_without_gaps_or_repeats(ana, ben):
    made = [ana.post("/posts", {"body": str(n)})["id"] for n in range(33)]
    seen, cursor = [], {}
    while True:
        page = ben.get("/posts", **cursor)
        seen += [p["id"] for p in page["items"]]
        if not page["next"]:
            break
        cursor = page["next"]
    assert seen == made[::-1]
    assert ben.get("/posts", scope="following")["items"] == []


def test_chat_is_private_and_persistent(ana, ben, cy):
    c = ana.post("/chats/with/ben", expect=200)
    assert ben.post("/chats/with/ana", expect=200)["id"] == c["id"]
    m = ana.post(f"/chats/{c['id']}/messages", {"body": "Hey", "client_key": "key-000001"})
    again = ana.post(f"/chats/{c['id']}/messages", {"body": "Hey", "client_key": "key-000001"})
    assert again["seq"] == m["seq"]  # a retried send is stored once
    assert ben.get("/pulse")["unread_messages"] == 1
    got = ben.get(f"/chats/{c['id']}")
    assert [(x["body"], x["mine"]) for x in got["messages"]] == [("Hey", False)] and got["unread"] == 1
    ben.post(f"/chats/{c['id']}/read", {"seq": 10**9}, 204)
    assert ben.get("/pulse")["unread_messages"] == 0 and ana.get(f"/chats/{c['id']}")["their_read_seq"] == m["seq"]
    ben.post(f"/chats/{c['id']}/messages", {"body": "Yo", "client_key": "key-000001"})
    assert [x["body"] for x in ana.get(f"/chats/{c['id']}", after=m["seq"])["messages"]] == ["Yo"]
    for call in (lambda: cy.get(f"/chats/{c['id']}", 404), lambda: cy.post(f"/chats/{c['id']}/messages", {"body": "x", "client_key": "key-000002"}, 404),
                 lambda: cy.post(f"/chats/{c['id']}/read", {"seq": 1}, 404)):
        call()
    assert cy.get("/chats") == []


def test_older_messages_load_in_pages(ana, ben):
    c = ana.post("/chats/with/ben", expect=200)["id"]
    for n in range(45):
        ana.post(f"/chats/{c}/messages", {"body": str(n), "client_key": f"key-{n:06d}"})
    first = ben.get(f"/chats/{c}")
    assert first["has_older"] and first["messages"][-1]["body"] == "44" and len(first["messages"]) == 40
    older = ben.get(f"/chats/{c}", before=first["messages"][0]["seq"])
    assert [m["body"] for m in older["messages"]] == ["0", "1", "2", "3", "4"] and not older["has_older"]


def test_message_privacy_setting(ana, ben):
    ana.patch("/me", {"messages_from": "following"})
    assert ben.get("/users/ana")["can_message"] is False
    ben.post("/chats/with/ana", expect=403)
    ana.post("/users/ben/follow", expect=200)
    ben.post("/chats/with/ana", expect=200)
    ben.post("/chats/with/ben", expect=422)


def test_hangouts(ana, ben, cy):
    body = {"title": "Jam", "location": "Lawn", "starts_at": soon(), "capacity": 2}
    ana.post("/hangouts", {**body, "starts_at": soon(days=-1)}, 422)
    ana.post("/hangouts", {**body, "starts_at": "2030-01-01T10:00:00"}, 422)
    h = ana.post("/hangouts", body)
    assert h["going"] == 1 and h["joined"]
    ben.put(f"/hangouts/{h['id']}/join")
    assert ben.put(f"/hangouts/{h['id']}/join")["going"] == 2  # joining twice counts once
    assert cy.put(f"/hangouts/{h['id']}/join", expect=409)["error"]["code"] == "full"
    ben.put(f"/hangouts/{h['id']}", body, 403)
    ben.post(f"/hangouts/{h['id']}/cancel", expect=403)
    ana.delete(f"/hangouts/{h['id']}/join", 409)
    assert ben.delete(f"/hangouts/{h['id']}/join", 200)["going"] == 1
    cy.put(f"/hangouts/{h['id']}/join")
    ana.put(f"/hangouts/{h['id']}", {**body, "title": "Jam moved"})
    assert ana.post(f"/hangouts/{h['id']}/cancel", expect=200)["cancelled"]
    ben.put(f"/hangouts/{h['id']}/join", expect=409)
    assert {n["kind"] for n in cy.get("/notifications")["items"]} == {"hangout_changed", "hangout_cancelled"}
    assert ana.get("/hangouts")["items"] == [] and len(cy.get("/hangouts", when="joined")["items"]) == 1


def test_campus_hangouts_use_the_campus_on_the_server(ana, ben, cy):
    with write_session() as db:
        db.add_all([Campus(id="north", name="North"), Campus(id="south", name="South")])
        db.commit()
        for u, c in ((ana, "north"), (ben, "north"), (cy, "south")):
            db.get(User, u.id).campus_id = c
        db.commit()
    h = ana.post("/hangouts", {"title": "North only", "location": "Hall", "starts_at": soon(), "campus_only": True})
    ben.put(f"/hangouts/{h['id']}/join")
    cy.get(f"/hangouts/{h['id']}", 404)
    cy.put(f"/hangouts/{h['id']}/join", expect=404)
    assert cy.get("/hangouts")["items"] == [] and cy.get("/search", q="north")["hangouts"] == []


def test_notifications_respect_settings_and_ownership(ana, ben):
    p = ana.post("/posts", {"body": "x"})
    ben.put(f"/posts/{p['id']}/like")
    ben.delete(f"/posts/{p['id']}/like", 200)
    ben.put(f"/posts/{p['id']}/like")
    items = ana.get("/notifications")["items"]
    assert [n["kind"] for n in items] == ["like"] and ana.get("/pulse")["unread_notifications"] == 1
    ben.post(f"/notifications/{items[0]['id']}/read", expect=404)
    ana.post(f"/notifications/{items[0]['id']}/read", expect=204)
    assert ana.get("/pulse")["unread_notifications"] == 0 and ana.get("/notifications")["items"][0]["read"]
    ana.patch("/me", {"preferences": {"notify_follows": False}})
    ben.post("/users/ana/follow", expect=200)
    assert len(ana.get("/notifications")["items"]) == 1
