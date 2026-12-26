"""Drives Musicly in real browsers against a real API and a throwaway database, with real audio playback.

    pip install playwright && python -m playwright install chromium
    cd frontend && npm run build
    python e2e/run.py [folder for screenshots]
"""
import io
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
from datetime import datetime, timedelta
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
WEB, PASSWORD = "http://127.0.0.1:4173", "browser-test-26"
SPY = "window.__audios = []; const A = window.Audio; window.Audio = function (...a) { const x = new A(...a); window.__audios.push(x); return x; };"


def wait(url):
    for _ in range(150):
        try:
            return urllib.request.urlopen(url, timeout=1)
        except OSError:
            time.sleep(0.15)
    raise SystemExit(f"{url} did not start")


def start_api(db):
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", "8010", "--log-level", "warning"], cwd=ROOT / "backend",
                         env={**os.environ, "DATABASE_URL": f"sqlite:///{db.as_posix()}"})
    wait("http://127.0.0.1:8010/health")
    return p


def tone():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 22050, 0, "NONE", ""))
        w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i / 9) * min(1, i / 30000))) for i in range(22050 * 6)))
    return buf.getvalue()


class Browser:
    def __init__(self, browser, problems, **kw):
        self.ctx = browser.new_context(viewport={"width": 1360, "height": 860}, timezone_id="Asia/Kolkata", locale="en-IN", **kw)
        self.ctx.add_init_script(SPY)
        self.p = self.ctx.new_page()
        self.p.on("pageerror", lambda e: problems.append(f"page error: {e}"))
        self.p.on("console", lambda m: problems.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)

    def btn(self, name, exact=True, within=None):
        return (within or self.p).get_by_role("button", name=name, exact=exact).locator("visible=true").first

    def fill(self, label, value):
        self.p.get_by_label(label, exact=True).locator("visible=true").first.fill(value)

    def see(self, text, exact=False, timeout=6000):
        expect(self.p.get_by_text(text, exact=exact).locator("visible=true").first).to_be_visible(timeout=timeout)

    def go(self, path):
        self.p.goto(WEB + path)

    def audio(self, expr):
        return self.p.evaluate(f"(() => {{ const a = window.__audios[0]; return {expr}; }})()")

    def playing(self):
        """True only when the audio element itself moves forward."""
        a = self.audio("a.currentTime")
        self.p.wait_for_timeout(900)
        return self.audio("a.currentTime") > a + 0.4 and not self.audio("a.paused")

    def register(self, username):
        self.go("/register")
        for k, v in [("Name", username.title()), ("Username", username), ("Email", f"{username}@t.example"), ("Password", PASSWORD)]:
            self.fill(k, v)
        self.btn("Create account").click()
        self.see(f"Hi, {username.title()}")

    def shot(self, name):
        if SHOTS:
            SHOTS.mkdir(parents=True, exist_ok=True)
            self.p.wait_for_timeout(500)
            self.p.screenshot(path=str(SHOTS / f"{name}.png"))


def ok(text):
    print("ok ", text, flush=True)


def main():
    tmp = Path(tempfile.mkdtemp())
    db, problems = tmp / "e2e.db", []
    api = start_api(db)
    web = subprocess.Popen([shutil.which("npx"), "vite", "preview", "--port", "4173", "--host", "127.0.0.1", "--strictPort"], cwd=ROOT / "frontend", stdout=subprocess.DEVNULL)
    wait(WEB)
    try:
        with sync_playwright() as pw:
            chrome = pw.chromium.launch(args=["--autoplay-policy=user-gesture-required"])
            a, b = Browser(chrome, problems), Browser(chrome, problems)
            p = a.p

            # accounts
            a.go("/chats")
            expect(p).to_have_url(re.compile("/login"))
            a.register("asha")
            b.go("/register")
            for k, v in [("Name", "Copy"), ("Username", "ASHA"), ("Email", "c@t.example"), ("Password", PASSWORD)]:
                b.fill(k, v)
            b.btn("Create account").click()
            b.see("That username is taken.")
            b.register("bilal")
            p.reload()
            a.see("Hi, Asha")
            ok("protected routes redirect, duplicate names are refused, sign-in survives a refresh")

            # playback
            a.go("/music")
            btn = a.btn("Play Attendance at Nine")
            btn.click()
            expect(a.btn("Pause")).to_be_visible()
            p.wait_for_timeout(600)
            assert a.playing(), "audio did not advance"
            duration = a.audio("a.duration")
            assert 80 < duration < 84, duration
            wave_bar = p.get_by_role("slider", name="Seek").first
            box = wave_bar.bounding_box()
            p.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + 10)
            p.wait_for_timeout(300)
            assert abs(a.audio("a.currentTime") / duration - 0.5) < 0.05, "seek"
            a.btn("Next track").click()
            expect(p.get_by_label("Music player").get_by_text("Canteen Line")).to_be_visible()
            p.wait_for_timeout(500)
            assert a.playing()
            a.btn("Previous track").click()
            expect(p.get_by_label("Music player").get_by_text("Attendance at Nine")).to_be_visible()
            p.get_by_label("Volume").fill("0.3")
            assert abs(a.audio("a.volume") - 0.3) < 0.01
            a.btn("Pause").click()
            p.wait_for_timeout(300)
            assert a.audio("a.paused")
            p.locator("main").click(position={"x": 5, "y": 5})
            p.keyboard.press("Space")
            p.wait_for_timeout(500)
            assert not a.audio("a.paused"), "space bar"
            ok("a real MP3 plays, seeks, skips, pauses and changes volume")

            # queue, repeat, end of track
            a.btn("Repeat is off").click()
            a.btn("Repeating the queue").click()
            p.evaluate("window.__audios[0].currentTime = window.__audios[0].duration - 1.2")
            p.wait_for_timeout(2600)
            assert a.audio("a.currentTime") < 5 and not a.audio("a.paused"), "repeat one"
            a.btn("Repeating this track").click()
            a.btn("Queue").click()
            panel = p.get_by_label("Queue", exact=True).locator("visible=true").last
            a.btn("Move Chai After Viva up").click()
            expect(panel.locator("li").first).to_contain_text("Chai After Viva")
            a.btn("Remove Canteen Line from the queue").click()
            p.evaluate("window.__audios[0].currentTime = window.__audios[0].duration - 1.2")
            expect(p.get_by_label("Music player").get_by_text("Chai After Viva")).to_be_visible(timeout=6000)
            a.shot("player-queue")
            p.reload()
            expect(p.get_by_label("Music player").get_by_text("Chai After Viva")).to_be_visible(timeout=8000)
            assert a.audio("a.paused")
            a.btn("Play").click()
            p.wait_for_timeout(700)
            assert a.playing()
            ok("repeat, queue order and automatic advance work; the queue comes back paused after a refresh")

            # radio
            a.go("/radios")
            a.btn("Tune in to First Bell").click()
            expect(a.btn("Stop First Bell")).to_be_visible()
            p.wait_for_timeout(1500)
            assert a.playing()
            on_air = p.evaluate("fetch('/api/radios').then(r => r.json()).then(r => r.find(s => s.name === 'First Bell').now)")
            drift = abs(on_air["offset_ms"] / 1000 - a.audio("a.currentTime"))
            assert drift < 2.5, f"radio is {drift:.1f}s away from the schedule"
            a.shot("radios")
            ok(f"radio joins the shared schedule ({drift:.1f} s apart)")

            # a track with no file
            path = ROOT / "backend/library/canteen-line.mp3"
            away = path.with_suffix(".away")
            path.rename(away)
            try:
                a.go("/music")
                a.see("Unavailable: the audio file is missing")
                expect(a.btn("Play Canteen Line")).to_be_disabled()
            finally:
                away.rename(path)
            ok("a missing audio file is shown as unavailable")

            # favourites, playlists
            a.go("/music")
            p.get_by_text("Farewell Practice").hover()
            a.btn("Add Farewell Practice to favorites").click()
            expect(a.btn("Remove Farewell Practice from favorites")).to_be_visible()
            p.get_by_role("tab", name="Favorites").click()
            a.see("Farewell Practice")
            a.btn("New playlist").click()
            a.fill("Name", "Bus ride")
            a.btn("Create playlist").click()
            a.see("This playlist is empty")
            a.go("/music")
            for t in ("Two Wheeler Home", "Fog on the Main Gate"):
                a.btn(f"More for {t}").click()
                p.get_by_role("menuitem", name="Add to playlist").click()
                p.get_by_role("dialog").get_by_role("button", name=re.compile("Bus ride")).click()
                a.see("Added to Bus ride")
                expect(p.get_by_role("dialog")).to_have_count(0)
            a.btn("More for Two Wheeler Home").click()
            p.get_by_role("menuitem", name="Add to playlist").click()
            p.get_by_role("dialog").get_by_role("button", name=re.compile("Bus ride")).click()
            a.see("is already in Bus ride")
            a.btn("Close").click()
            p.get_by_role("tab", name="Your playlists").click()
            p.get_by_role("link", name=re.compile("Bus ride")).click()
            a.see("2 tracks")
            p.get_by_text("Fog on the Main Gate").hover()
            a.btn("Move Fog on the Main Gate up").click()
            expect(p.locator(".sortable").first).to_contain_text("Fog on the Main Gate")
            p.wait_for_timeout(500)
            p.reload()
            expect(p.locator(".sortable").first).to_contain_text("Fog on the Main Gate")
            first, second = p.locator(".sortable").nth(0).bounding_box(), p.locator(".sortable").nth(1).bounding_box()
            p.mouse.move(first["x"] + 8, first["y"] + 30)
            p.mouse.down()
            p.mouse.move(first["x"] + 8, second["y"] + 50, steps=12)
            p.mouse.up()
            p.wait_for_timeout(700)
            p.reload()
            expect(p.locator(".sortable").first).to_contain_text("Two Wheeler Home")
            a.shot("playlist")
            playlist_url = p.url
            ok("favorites and playlists save; order changes by button and by dragging; duplicates are refused")

            # upload
            a.go("/music?tab=uploads")
            a.btn("Upload").click()
            p.get_by_label("Audio file").set_input_files({"name": "Rooftop take.wav", "mimeType": "audio/wav", "buffer": tone()})
            expect(p.get_by_label("Title")).to_have_value("Rooftop take")
            expect(a.btn("Upload", within=p.get_by_role("dialog"))).to_be_disabled()
            p.get_by_label("I made this recording, or I have permission to share it.").check()
            a.btn("Upload", within=p.get_by_role("dialog")).click()
            a.see("Rooftop take uploaded")
            peaks = p.evaluate("fetch('/api/tracks?mine=true').then(r => r.json()).then(r => r.items[0].peaks)")
            assert len(peaks) == 96 and peaks[0] < peaks[60], "waveform read from the file"
            a.btn("Play Rooftop take").click()
            p.wait_for_timeout(700)
            assert a.playing()
            ok("an uploaded recording gets its own waveform and plays")

            # social
            a.go(playlist_url.replace(WEB, ""))
            a.btn("Share").click()
            a.fill("What are you listening to?", "For the 9:40 bus.")
            a.btn("Post").click()
            expect(p.locator(".post").first).to_contain_text("For the 9:40 bus.")
            b.go("/vibeboard")
            b.btn("Like, 0 likes").click()
            expect(b.btn("Unlike, 1 like")).to_be_visible()
            b.p.get_by_role("link", name="Open, 0 comments").click()
            b.fill("Add a comment", "Saved it.")
            b.btn("Comment").click()
            expect(b.p.locator(".comments")).to_contain_text("Saved it.")
            assert b.p.get_by_role("button", name="Post options").count() == 0
            b.go("/people/asha")
            b.btn("Follow").click()
            expect(b.btn("Following")).to_be_visible()
            b.shot("profile")
            expect(p.get_by_role("link", name="Notifications, 3 unread")).to_be_visible(timeout=12000)
            p.get_by_role("link", name="Notifications, 3 unread").click()
            a.shot("notifications")
            p.get_by_text("commented on your post").click()
            a.see("Saved it.")
            expect(p.get_by_role("link", name="Notifications, 2 unread")).to_be_visible()
            ok("posts, likes, comments, follows and notifications, across two accounts")

            # chat
            b.go("/people/asha")
            b.btn("Message").click()
            b.p.get_by_label("Message", exact=True).fill("Are you on the bus?")
            b.p.keyboard.press("Enter")
            b.see("Are you on the bus?")
            chat = b.p.url
            a.go("/chats")
            a.see("Are you on the bus?")
            p.get_by_role("link", name=re.compile("Bilal")).click()
            p.get_by_label("Message", exact=True).fill("Window seat.")
            started = time.time()
            p.keyboard.press("Enter")
            b.see("Window seat.")
            took = time.time() - started
            expect(b.p.get_by_text(re.compile(", read$"))).to_be_visible(timeout=6000)
            b.btn("Send a track").click()
            b.p.get_by_role("dialog").get_by_role("button", name=re.compile("Fog on the Main Gate")).click()
            expect(a.btn("Play Fog on the Main Gate")).to_be_visible(timeout=6000)
            a.shot("chat")
            b.ctx.route("**/messages", lambda r: r.abort())
            b.p.get_by_label("Message", exact=True).fill("Lost signal")
            b.p.keyboard.press("Enter")
            b.see("Not sent.")
            b.ctx.unroute("**/messages")
            b.btn("Try again").click()
            expect(b.p.get_by_text("Not sent.")).to_have_count(0)
            a.see("Lost signal")
            c = Browser(chrome, problems)
            c.register("chirag")
            c.go(chat.replace(WEB, ""))
            c.see("This conversation was not found.")
            ok(f"messages arrive in {took:.1f} s, failed sends say so and can be retried, outsiders see nothing")

            # hangouts
            a.go("/hangouts")
            a.btn("Plan a hangout").click()
            a.fill("What is happening?", "Rooftop listening")
            a.fill("Where?", "Block C roof")
            a.fill("When?", (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%dT18:00"))
            a.fill("Places (optional)", "2")
            a.btn("Create hangout").click()
            a.see("1 person going of 2 places")
            hangout = p.url.replace(WEB, "")
            b.go(hangout)
            b.btn("Join").click()
            b.see("2 people going of 2 places")
            c.go(hangout)
            expect(c.btn("Full")).to_be_disabled()
            b.shot("hangout")
            a.btn("Cancel").click()
            a.btn("Cancel hangout").click()
            a.see("This hangout was cancelled.")
            b.go("/notifications")
            b.see("Rooftop listening")
            ok("hangouts fill up, refuse a third person, and tell people when cancelled")

            # settings
            a.go("/settings")
            p.get_by_role("tab", name="App and privacy").click()
            p.get_by_role("tab", name="Light").click()
            expect(p.locator("html")).to_have_attribute("data-theme", "light")
            p.get_by_role("switch", name=re.compile("Private account")).click(force=True)
            p.wait_for_timeout(600)
            p.reload()
            expect(p.locator("html")).to_have_attribute("data-theme", "light")
            a.go("/")
            a.shot("home-light")
            c.go("/people/asha")
            c.see("This account is private")
            c.btn("Ask to follow").click()
            expect(c.btn("Requested")).to_be_visible()
            a.go("/notifications")
            a.btn("Accept").click()
            c.p.reload()
            c.see("Bus ride")
            ok("theme and privacy settings take effect and persist; follow requests work")

            # games
            b.go("/games/name-that-track")
            b.btn("Start").click()
            for n in range(5):
                expect(b.p.locator(".answers button").first).to_be_enabled()
                b.p.wait_for_timeout(500)
                if n == 0:
                    b.shot("quiz")
                b.p.keyboard.press("1")
                b.btn("See your score" if n == 4 else "Next clip").click()
            b.see("of 500")
            b.go("/games")
            expect(b.p.locator(".leaders")).to_contain_text("Bilal")
            b.go("/music")
            b.btn("Play Canteen Line").click()  # the main player must stay quiet during the game
            b.p.wait_for_timeout(500)
            b.p.get_by_role("link", name="Games").click()
            b.p.get_by_role("link", name=re.compile("Tap the Beat")).click()
            b.p.get_by_role("button", name=re.compile("Attendance at Nine")).click()
            b.btn("Start").click()
            expect(b.p.get_by_label("Tap on the beat")).to_be_enabled(timeout=8000)
            b.p.evaluate("""() => { const a = window.__audios.at(-1), beat = 60 / 122; let n = Math.ceil(a.currentTime / beat);
              const t = setInterval(() => { if (a.paused) return clearInterval(t); if (a.currentTime >= n * beat) { n++; window.dispatchEvent(new KeyboardEvent('keydown', { code: 'Space' })); } }, 4); }""")
            b.p.wait_for_timeout(4000)
            b.shot("beat")
            assert b.audio("a.paused"), "the space bar restarted the main player"
            b.see("of 100", timeout=25000)
            score = int(re.match(r"\d+", b.p.locator(".score").inner_text()).group())
            assert score >= 85, f"tapping exactly on the beat scored {score}"
            b.see("Your best on this track.")
            ok(f"both games finish and save; machine-timed taps score {score} of 100")

            # not found, search, failure
            a.go("/nowhere")
            a.see("This page does not exist")
            p.get_by_role("searchbox").first.fill("neon")
            p.keyboard.press("Enter")
            a.see("Two Wheeler Home")
            api.terminate()
            api.wait()
            a.go("/")
            a.see("Musicly is not answering")
            api = start_api(db)
            a.btn("Try again").click()
            a.see("Hi, Asha")
            a.go(playlist_url.replace(WEB, ""))
            a.see("Fog on the Main Gate")
            ok("unknown pages, search, a stopped server and recovery; everything is still there after a restart")

            # layout
            pid = playlist_url.rsplit("/", 1)[-1]
            a.btn("Play", within=p.locator("main")).click()
            for w, h in [(360, 740), (768, 1024), (1024, 768), (1360, 860)]:
                p.set_viewport_size({"width": w, "height": h})
                for path in ("", "music", f"playlists/{pid}", "radios", "trends", "companion", "vibeboard", "people", "people/asha", "chats", chat.replace(WEB + "/", ""), "hangouts",
                             hangout[1:], "games", "games/tap-the-beat", "notifications", "settings", "search?q=a"):
                    a.go(f"/{path}")
                    p.wait_for_timeout(320)
                    over = p.evaluate("document.documentElement.scrollWidth - innerWidth")
                    if over > 0:
                        problems.append(f"/{path} is {over}px too wide at {w}")
            ok("no page scrolls sideways at 360, 768, 1024 or 1360 px")

            # account removal
            c.go("/settings")
            c.p.get_by_role("tab", name="Account").click()
            c.btn("Delete account").click()
            c.fill("Your password", PASSWORD)
            c.btn("Delete my account").click()
            expect(c.p).to_have_url(re.compile("/login"))
            b.go("/people/chirag")
            b.see("This person was not found.")
            ok("an account can be deleted")
            chrome.close()
    finally:
        web.terminate()
        api.terminate()
    if problems:
        print("PROBLEMS:", *dict.fromkeys(problems), sep="\n  ")
        raise SystemExit(1)
    print("All flows passed.")


if __name__ == "__main__":
    main()
