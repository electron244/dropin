import json
from concurrent.futures import ThreadPoolExecutor

from config import settings
from models import Track
from routers.music import on_air

from .conftest import wav


def test_library_is_playable_and_seekable(ana, library):
    assert len(library) == 10 and all(t["available"] and len(t["peaks"]) == 96 for t in library)
    r = ana.c.get(library[0]["audio_url"], headers={"Range": "bytes=1000-1999"})
    assert r.status_code == 206 and len(r.content) == 1000 and r.headers["content-type"] == "audio/mpeg"


def test_a_missing_file_is_reported_not_faked(ana, library):
    from views import LIBRARY_DIR

    path = LIBRARY_DIR / "canteen-line.mp3"
    away = path.with_suffix(".away")
    path.rename(away)
    try:
        t = ana.get("/tracks", q="canteen")["items"][0]
        assert t["available"] is False
        ana.get(f"/tracks/{t['id']}/audio", 404)
    finally:
        away.rename(path)


def test_search_and_filters(ana):
    assert [t["title"] for t in ana.get("/tracks", q="chai")["items"]] == ["Chai After Viva"]
    assert {t["genre"] for t in ana.get("/tracks", genre="House")["items"]} == {"House"}
    found = ana.get("/search", q="neon")
    assert len(found["tracks"]) == 2 and found["people"] == []


def test_upload_rules(ana, ben):
    ana.upload(wav(), 422, rights_confirmed="false")
    ana.upload(b"MZ" + b"\0" * 5000, 422)
    ana.upload(b"ID3" + b"\0" * 5000, 422)
    assert list(settings.media_dir.glob("t*")) == []  # rejected files are not left behind
    t = ana.upload(wav(3), peaks=json.dumps([5, 400, -3]))
    assert t["duration_ms"] == 3000 and t["peaks"] == [5, 100, 0] and t["is_public"] is False
    ben.get(f"/tracks/{t['id']}", 404)
    ben.get(f"/tracks/{t['id']}/audio", 404)
    ben.delete(f"/tracks/{t['id']}", 404)
    pub = ana.upload(wav(), is_public="true")
    ben.delete(f"/tracks/{pub['id']}", 403)
    ana.delete(f"/tracks/{pub['id']}")
    ben.get(f"/tracks/{pub['id']}", 404)


def test_favorites(ana, ben, library):
    tid = library[0]["id"]
    ana.put(f"/tracks/{tid}/favorite", expect=204)
    ana.put(f"/tracks/{tid}/favorite", expect=204)
    assert [t["id"] for t in ana.get("/favorites")] == [tid]
    assert ben.get("/favorites") == []
    ana.delete(f"/tracks/{tid}/favorite")
    assert ana.get("/favorites") == []


def test_only_real_listens_count(ana, ben, library):
    tid = library[0]["id"]
    assert ana.post(f"/tracks/{tid}/plays", {"listened_ms": 4000}, 200)["counted"] is False
    assert ana.post(f"/tracks/{tid}/plays", {"listened_ms": 31000}, 200)["counted"] is True
    assert ana.post(f"/tracks/{tid}/plays", {"listened_ms": 31000}, 200)["counted"] is False  # too soon to be a second listen
    ben.post(f"/tracks/{tid}/plays", {"listened_ms": 60000}, 200)
    top = ana.get("/trends")["tracks"]
    assert [(x["track"]["id"], x["plays"], x["listeners"]) for x in top] == [(tid, 2, 2)]
    assert ben.get("/users/ana")["last_listened"]["track"]["id"] == tid
    ana.patch("/me", {"share_listening": False})
    assert ben.get("/users/ana")["last_listened"] is None


def test_radio_schedule_is_the_same_for_everyone(ana):
    a, b = Track(duration_ms=60_000), Track(duration_ms=30_000)
    assert on_air([a, b], 10) == (0, 10_000) and on_air([a, b], 75.5) == (1, 15_500) and on_air([a, b], 90) == (0, 0)
    stations = ana.get("/radios")
    assert len(stations) == 3 and all(s["available"] and s["now"]["track"]["available"] for s in stations)


def test_companion_prefers_favourites_of_the_mood(ana, library):
    fav = next(t for t in library if t["mood"] == "night")
    ana.put(f"/tracks/{fav['id']}/favorite", expect=204)
    got = ana.get("/companion", mood="night")["tracks"]
    assert got[0]["id"] == fav["id"] and {t["mood"] for t in got} == {"night"}
    ana.get("/companion", 422, mood="angry")


def test_playlist_workflow(ana, ben, library):
    ids = [t["id"] for t in library[:3]]
    p = ana.post("/playlists", {"name": "Mix", "is_public": False})
    for t in ids:
        ana.post(f"/playlists/{p['id']}/tracks", {"track_id": t})
    assert ana.post(f"/playlists/{p['id']}/tracks", {"track_id": ids[0]}, 409)["error"]["code"] == "already_added"
    ben.get(f"/playlists/{p['id']}", 404)
    out = ana.put(f"/playlists/{p['id']}/order", {"track_ids": ids[::-1]})
    assert [t["id"] for t in out["tracks"]] == ids[::-1]
    ana.put(f"/playlists/{p['id']}/order", {"track_ids": ids[:2]}, 409)
    ana.put(f"/playlists/{p['id']}/order", {"track_ids": [ids[0]] * 3}, 422)
    out = ana.delete(f"/playlists/{p['id']}/tracks/{ids[1]}", 200)
    assert out["track_count"] == 2 and [t["id"] for t in ana.get(f"/playlists/{p['id']}")["tracks"]] == [ids[2], ids[0]]
    ana.put(f"/playlists/{p['id']}", {"name": "Mix 2", "description": "d", "is_public": True})
    assert ben.get(f"/playlists/{p['id']}")["name"] == "Mix 2"
    ben.put(f"/playlists/{p['id']}", {"name": "Stolen"}, 403)
    ben.post(f"/playlists/{p['id']}/tracks", {"track_id": ids[1]}, 403)
    ben.delete(f"/playlists/{p['id']}", 403)
    ana.delete(f"/playlists/{p['id']}")
    ana.get(f"/playlists/{p['id']}", 404)


def test_private_uploads_stay_hidden_inside_public_playlists(ana, ben):
    t = ana.upload(wav())
    p = ana.post("/playlists", {"name": "Mixed"})
    ana.post(f"/playlists/{p['id']}/tracks", {"track_id": t["id"]})
    seen = ben.get(f"/playlists/{p['id']}")
    assert seen["tracks"] == [] and seen["hidden_tracks"] == 1 and seen["track_count"] == 0


def test_quiz_is_scored_on_the_server(ana, ben):
    r = ana.post("/games/quiz")
    assert len(r["options"]) == 4 and r["history"] == [] and "right" not in r and "track_id" not in str(r)
    assert ana.c.get(r["clip_url"], headers={"Range": "bytes=0-99"}).status_code == 206
    assert ben.c.get(r["clip_url"]).status_code == 404
    ben.post(f"/games/quiz/{r['id']}/answer", {"choice": 0}, 404)
    ana.get(f"/games/quiz/{r['id']}/1/clip", 404)  # no peeking ahead
    total = 0
    while not r["finished"]:
        r = ana.post(f"/games/quiz/{r['id']}/answer", {"choice": 0}, 200)
        last = r["history"][-1]
        assert (last["points"] >= 40) == (last["right"] == 0)
        total += last["points"]
    assert r["score"] == total and len(r["history"]) == 5
    ana.post(f"/games/quiz/{r['id']}/answer", {"choice": 0}, 409)
    assert ben.get("/games/quiz/leaders") == [{"person": {**ben.get("/games/quiz/leaders")[0]["person"], "username": "ana"}, "score": total}]


def test_beat_best_only_goes_up(ana, library):
    tid = library[0]["id"]
    assert ana.post("/games/beat", {"track_id": tid, "score": 70}, 200) == {"best": 70, "is_best": True}
    assert ana.post("/games/beat", {"track_id": tid, "score": 50}, 200) == {"best": 70, "is_best": False}
    ana.post("/games/beat", {"track_id": tid, "score": 101}, 422)


def test_simultaneous_playlist_adds_keep_every_track(ana, library):
    p = ana.post("/playlists", {"name": "Race"})
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda t: ana.call("POST", f"/playlists/{p['id']}/tracks", json={"track_id": t["id"]}).status_code, library))
    assert codes == [201] * 10 and ana.get(f"/playlists/{p['id']}")["track_count"] == 10
