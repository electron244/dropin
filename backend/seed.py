"""Fictional people and activity for trying the app. Runs only on a database with no accounts."""
import random
from datetime import timedelta

from sqlalchemy import func, select

from auth import hash_password
from database import new_id, utcnow, write_session
from models import (Campus, Comment, Conversation, ConversationMember, Favorite, Follow, Hangout, HangoutMember, Like, Message,
                    Notification, Play, Playlist, PlaylistItem, Post, Track, User)

DEMO_PASSWORD = "demo-music-2026"
PEOPLE = [
    ("mira_demo", "Mira Example", "Second year. Makes playlists instead of notes.", 0), ("arjun_demo", "Arjun Sample", "Guitar in Block C most evenings.", 0),
    ("tara_demo", "Tara Placeholder", "Night bus, window seat, synths.", 0), ("kabir_demo", "Kabir Mock", "Runs the open mic. Come sing badly.", 0),
    ("noor_demo", "Noor Fictional", "Ambient only during exams.", 1), ("dev_demo", "Dev Testcase", "", 1), ("lena_demo", "Lena Private", "Asks before you follow.", 0),
]


def seed() -> None:
    rng = random.Random(4)
    with write_session() as db:
        if db.scalar(select(func.count(User.id))):
            print("This database already has accounts. Nothing changed.")
            return
        camps = [Campus(name="Riverside Campus (demo)"), Campus(name="Hillview Institute (demo)")]
        db.add_all(camps)
        db.flush()
        pw, now = hash_password(DEMO_PASSWORD), utcnow()
        people = [User(username=u, email=f"{u}@example.com", display_name=n, bio=b, campus_id=camps[c].id, password_hash=pw, is_private=u == "lena_demo",
                       created_at=now - timedelta(days=40 - i)) for i, (u, n, b, c) in enumerate(PEOPLE)]
        db.add_all(people)
        db.flush()
        mira, arjun, tara, kabir, noor, dev, lena = people
        T = {t.slug: t for t in db.scalars(select(Track).where(Track.slug.is_not(None)))}
        tracks = list(T.values())

        for a, b in [(mira, arjun), (mira, tara), (mira, kabir), (arjun, mira), (arjun, kabir), (tara, mira), (tara, noor), (kabir, mira), (kabir, arjun),
                     (kabir, tara), (noor, tara), (noor, mira), (dev, mira), (dev, noor), (lena, mira)]:
            db.add(Follow(follower_id=a.id, followee_id=b.id))
        db.add(Follow(follower_id=arjun.id, followee_id=lena.id, accepted=False))

        taste = {mira.id: "Lo-fi", arjun.id: "Indie pop", tara.id: "Synthwave", kabir.id: "House", noor.id: "Ambient", dev.id: "House", lena.id: "Lo-fi"}
        for u in people:
            weights = [6 if t.genre == taste[u.id] else 2 if t.mood in ("night", "upbeat") else 1 for t in tracks]
            for t in rng.choices(tracks, weights, k=rng.randint(9, 20)):
                db.add(Play(user_id=u.id, track_id=t.id, created_at=now - timedelta(hours=rng.uniform(0.3, 160))))
            for t in rng.sample(tracks, 3):
                db.add(Favorite(user_id=u.id, track_id=t.id))

        def playlist(owner, name, description, slugs, **kw):
            p = Playlist(id=new_id(), owner_id=owner.id, name=name, description=description, updated_at=now - timedelta(days=rng.randint(0, 5)), **kw)
            p.items = [PlaylistItem(track_id=T[s].id, position=i) for i, s in enumerate(slugs)]
            db.add(p)
            return p

        study = playlist(mira, "Unit test eve", "Low volume, no words.", ["monsoon-corridor", "library-closes-at-ten", "last-bench-lullaby", "fog-on-the-main-gate"])
        playlist(mira, "Draft ideas", "", ["canteen-line"], is_public=False)
        ride = playlist(tara, "Window seat", "For the 9:40 bus.", ["two-wheeler-home", "streetlight-semester", "fog-on-the-main-gate"])
        playlist(kabir, "Annual day warm-up", "Before the doors open.", ["attendance-at-nine", "canteen-line", "farewell-practice"])
        db.flush()

        posts = []
        for hours, who, body, extra in [
            (90, noor, "Finished the lab report to this. Twice.", {"track_id": T["library-closes-at-ten"].id}), (62, kabir, "Open mic needs two more people. Any instrument. A comb counts.", {}),
            (40, tara, "New order for the bus playlist. The second track lands right at the bridge.", {"playlist_id": ride.id}),
            (27, arjun, "Learning the riff from this one. Slowly.", {"track_id": T["farewell-practice"].id}), (12, mira, "Unit test tomorrow. This is what I revise to.", {"playlist_id": study.id}),
            (5, dev, "This at 8 am is a mistake I would make again.", {"track_id": T["attendance-at-nine"].id}), (2, lena, "Only my followers can see this one.", {"followers_only": True})]:
            p = Post(id=new_id(), author_id=who.id, body=body, created_at=now - timedelta(hours=hours), **extra)
            posts.append(p)
            db.add(p)
        db.flush()
        for p in posts[:-1]:
            for u in rng.sample([x for x in people if x.id != p.author_id], rng.randint(1, 5)):
                db.add(Like(post_id=p.id, user_id=u.id))
        db.add_all([Comment(post_id=posts[1].id, author_id=arjun.id, body="In. Bringing the guitar with five strings.", created_at=now - timedelta(hours=60)),
                    Comment(post_id=posts[1].id, author_id=mira.id, body="I can hold the comb.", created_at=now - timedelta(hours=58)),
                    Comment(post_id=posts[4].id, author_id=tara.id, body="Saved. Good luck tomorrow.", created_at=now - timedelta(hours=10))])
        for who, kind, target, text, hours in [(tara, "comment", posts[4].id, "Saved. Good luck tomorrow.", 10), (kabir, "follow", kabir.username, "", 30)]:
            db.add(Notification(user_id=mira.id, actor_id=who.id, kind=kind, target_id=target, text=text, created_at=now - timedelta(hours=hours)))
        db.add(Notification(user_id=lena.id, actor_id=arjun.id, kind="follow_request", target_id=arjun.username, created_at=now - timedelta(hours=6)))

        def hangout(host, title, description, location, days, hour, going, **kw):
            at = (now + timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0)
            db.add(Hangout(id=new_id(), creator_id=host.id, title=title, description=description, location=location, starts_at=at,
                           created_at=at - timedelta(days=9), members=[HangoutMember(user_id=u.id) for u in (host, *going)], **kw))

        hangout(kabir, "Open mic, no judges", "Three minutes each. Sign up at the door.", "Amphitheatre steps", 3, 13, [arjun, mira, tara], capacity=40)
        hangout(noor, "Silent study with ambient", "Bring headphones. We press play together at the start.", "Library, second floor", 5, 11, [tara], capacity=12)
        hangout(arjun, "Four-chord workshop", "For people who own a guitar and have never tuned it.", "Block C common room", 8, 12, [mira], campus_id=camps[0].id)
        hangout(tara, "Late bus listening party", "One phone, one speaker, polite volume.", "Main gate bus stop", -6, 14, [mira, kabir])

        a, b = sorted((mira.id, tara.id))
        c = Conversation(id=new_id(), pair_key=f"{a}:{b}", updated_at=now - timedelta(minutes=48), members=[ConversationMember(user_id=mira.id), ConversationMember(user_id=tara.id)])
        db.add(c)
        db.flush()
        for n, (who, body, track, mins) in enumerate([(tara, "Did you move the fog track to the end?", None, 75), (mira, "Yes. It works better after midnight.", None, 70),
                                                      (tara, "Then this has to go before it.", T["streetlight-semester"].id, 50), (tara, "Trust me.", None, 48)]):
            db.add(Message(conversation_id=c.id, sender_id=who.id, body=body, track_id=track, client_key=f"seed-{n}-{c.id[:8]}", created_at=now - timedelta(minutes=mins)))
            db.flush()
            if n == 1:
                last_read = db.scalar(select(func.max(Message.seq)))
        for m in c.members:
            m.last_read_seq = last_read if m.user_id == mira.id else last_read + 2
        db.commit()
    print("Demo people added. Sign in as mira_demo, arjun_demo, tara_demo, kabir_demo, noor_demo, dev_demo or lena_demo.")
    print(f"Password for all of them: {DEMO_PASSWORD}")
