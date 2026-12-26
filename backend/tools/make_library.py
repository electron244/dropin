"""Composes and renders the bundled music from scratch, so every track is original to this project.

Needs numpy and ffmpeg:  python tools/make_library.py
Writes library/*.mp3 and library/library.json.
"""
import json
import subprocess
from pathlib import Path

import numpy as np

SR = 44100
OUT = Path(__file__).resolve().parent.parent / "library"
MINOR, MAJOR, DORIAN = (0, 2, 3, 5, 7, 8, 10), (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 9, 10)

# title, artist, album, genre, mood, bpm, root (MIDI), scale, chord degrees, style
TRACKS = [
    ("Last Bench Lullaby", "Paper Lanterns", "Hostel Rooftops", "Lo-fi", "calm", 72, 57, DORIAN, (0, 3, 4, 0), "lofi"),
    ("Monsoon Corridor", "Paper Lanterns", "Hostel Rooftops", "Lo-fi", "focus", 78, 53, MAJOR, (0, 5, 3, 4), "lofi"),
    ("Attendance at Nine", "The Proxies", "Internal Marks", "House", "upbeat", 122, 55, MINOR, (0, 5, 2, 6), "house"),
    ("Canteen Line", "The Proxies", "Internal Marks", "House", "upbeat", 118, 58, DORIAN, (0, 3, 0, 4), "house"),
    ("Library Closes at Ten", "Quiet Hours", "Reading Room", "Ambient", "focus", 64, 50, MAJOR, (0, 4, 5, 3), "ambient"),
    ("Fog on the Main Gate", "Quiet Hours", "Reading Room", "Ambient", "calm", 60, 52, MINOR, (0, 5, 3, 6), "ambient"),
    ("Two Wheeler Home", "Neon Ghat", "After Curfew", "Synthwave", "night", 96, 52, MINOR, (0, 5, 2, 6), "synth"),
    ("Streetlight Semester", "Neon Ghat", "After Curfew", "Synthwave", "night", 104, 57, MINOR, (0, 2, 6, 5), "synth"),
    ("Farewell Practice", "Block C Band", "Annual Day", "Indie pop", "upbeat", 108, 60, MAJOR, (0, 4, 5, 3), "pluck"),
    ("Chai After Viva", "Block C Band", "Annual Day", "Indie pop", "calm", 88, 55, MAJOR, (3, 4, 0, 5), "pluck"),
]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, a, d, s, r):
    """Attack, decay time constant to sustain, release (seconds)."""
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * (s + (1 - s) * np.exp(-np.maximum(0, t - a) / d))
    k = min(n, int(r * SR))
    e[n - k:] *= np.linspace(1, 0, k)
    return e


def tone(f, n, harmonics, bright, detune=0.0):
    """Additive oscillator. `bright` is how slowly the overtones fall away."""
    t = np.arange(n) / SR
    out = np.zeros(n)
    for d in ((-detune, detune) if detune else (0,)):
        g = f * (1 + d)
        for h in harmonics:
            if g * h < 14000:
                out += np.sin(2 * np.pi * g * h * t + h * 1.7 + d * 900) * h ** -bright
    return out / (len(harmonics) ** 0.5) / (2 if detune else 1)


def epiano(f, n):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t + 1.6 * np.exp(-t * 5) * np.sin(2 * np.pi * f * t) + 0.35 * np.exp(-t * 18) * np.sin(2 * np.pi * f * 14 * t))


def lowpass(x, cutoff):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / np.sqrt(1 + (f / cutoff) ** 6), len(x))


def highpass(x, cutoff):
    return x - lowpass(x, cutoff)


class Song:
    def __init__(self, spec, seed):
        *_, self.bpm, self.root, self.scale, self.chords, self.style = spec
        self.rng = np.random.default_rng(seed)
        self.beat = 60 / self.bpm
        self.bars = max(24, round(78 / (4 * self.beat) / 4) * 4)
        self.n = int((self.bars * 4 * self.beat + 3) * SR)
        self.dry = np.zeros((2, self.n))
        self.wet = np.zeros((2, self.n))
        self.duck = np.ones(self.n)

    def note(self, degree, octave=0):
        o, d = divmod(degree, 7)
        return self.root + self.scale[d] + 12 * (o + octave)

    def add(self, sig, beat, gain=1.0, pan=0.0, send=0.2, ducked=False):
        i = int(beat * self.beat * SR)
        sig = sig[: max(0, self.n - i)]
        if ducked:
            sig = sig * self.duck[i:i + len(sig)]
        for ch, g in enumerate((np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4))):
            self.dry[ch, i:i + len(sig)] += sig * gain * g * (1 - send * 0.5)
            self.wet[ch, i:i + len(sig)] += sig * gain * g * send

    def length(self, beats):
        return int(beats * self.beat * SR)

    # drums
    def kick(self, beat, gain):
        n = int(0.4 * SR)
        t = np.arange(n) / SR
        self.add(np.sin(2 * np.pi * (48 * t + 7 * (1 - np.exp(-t * 28)))) * np.exp(-t * 9), beat, gain, send=0.02)
        i = int(beat * self.beat * SR)
        m = min(int(0.28 * SR), self.n - i)
        if m > 0:
            self.duck[i:i + m] = np.minimum(self.duck[i:i + m], 0.35 + 0.65 * np.linspace(0, 1, m) ** 0.7)

    def snare(self, beat, gain, soft=False):
        n = int(0.24 * SR)
        t = np.arange(n) / SR
        noise = highpass(self.rng.normal(size=n), 900 if soft else 1500)
        self.add(noise * np.exp(-t * (26 if soft else 19)) * 0.4 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30) * 0.5, beat, gain, send=0.25)

    def hat(self, beat, gain, long=False):
        n = int((0.2 if long else 0.06) * SR)
        t = np.arange(n) / SR
        self.add(highpass(self.rng.normal(size=n), 7000) * np.exp(-t * (18 if long else 70)), beat, gain, pan=0.25, send=0.08)

    def section(self, bar):
        """0 to 3: how full the arrangement is."""
        p = bar / self.bars
        return 0 if p < 0.09 or p > 0.93 else 1 if p < 0.25 or 0.5 <= p < 0.6 else 3 if 0.6 <= p < 0.86 else 2

    def melody(self, bar):
        """A two-bar phrase, repeated with small changes so it is recognisable."""
        r = np.random.default_rng([self.root, len(self.chords), bar % 4])
        steps = sorted(r.choice(8, size=int(r.integers(3, 6)), replace=False))
        base = self.chords[bar % 4]
        return [(s / 2, base + int(r.choice([0, 2, 4, 7, 9, 1], p=[.24, .24, .2, .12, .08, .12]))) for s in steps]

    def render(self):
        drums = {"house": self.house, "synth": self.synth, "lofi": self.lofi, "pluck": self.pop, "ambient": lambda *_: None}[self.style]
        for bar in range(self.bars):
            drums(bar, self.section(bar))
        for bar in range(self.bars):
            self.harmony(bar, self.section(bar), self.chords[bar % 4])
        return self.master()

    def house(self, bar, s):
        for b in range(4):
            if s >= 1:
                self.kick(bar * 4 + b, 0.95)
            if s >= 2:
                self.hat(bar * 4 + b + 0.5, 0.2, True)
        if s >= 2:
            for b in (1, 3):
                self.snare(bar * 4 + b, 0.42)
            for q in range(16):
                self.hat(bar * 4 + q / 4, 0.05 + 0.04 * (q % 2))

    def synth(self, bar, s):
        if s >= 1:
            for b in (0, 2) + ((2.5,) if bar % 2 else ()):
                self.kick(bar * 4 + b, 0.9)
        if s >= 2:
            for b in (1, 3):
                self.snare(bar * 4 + b, 0.6)
            for q in range(8):
                self.hat(bar * 4 + q / 2, 0.1)

    def lofi(self, bar, s):
        if s >= 1:
            for b in (0, 2.5) if bar % 2 else (0, 1.75, 2.5):
                self.kick(bar * 4 + b, 0.7)
            for b in (1, 3):
                self.snare(bar * 4 + b + 0.02, 0.38, True)
        if s >= 2:
            for q in range(8):
                self.hat(bar * 4 + q / 2 + (0.09 if q % 2 else 0), 0.07 + 0.03 * (q % 2 == 0))

    def pop(self, bar, s):
        if s >= 1:
            for b in (0, 1.5, 2):
                self.kick(bar * 4 + b, 0.75)
        if s >= 2:
            for b in (1, 3):
                self.snare(bar * 4 + b, 0.48)
            for q in range(8):
                self.hat(bar * 4 + q / 2, 0.08 + 0.04 * (q % 2))

    def harmony(self, bar, s, c):
        at, st = bar * 4, self.style
        triad = [c, c + 2, c + 4, c + 6]
        saw, odd = range(1, 13), (1, 3, 5, 7)
        # pad or keys
        if st in ("ambient", "synth", "house"):
            n = self.length(4.4)
            for k, d in enumerate(triad[: 4 if st == "ambient" else 3]):
                sig = tone(hz(self.note(d, 0)), n, saw, 1.5 if st == "ambient" else 1.15, 0.0035) * env(n, 1.1 if st == "ambient" else 0.08, 3, 0.8, 0.5)
                self.add(sig, at, 0.17 if st == "ambient" else 0.12, (k - 1) * 0.5, 0.5, ducked=st == "house")
        else:
            for start, dur in ((0, 1.6), (1.75, 1.0), (2.75, 1.2)) if st == "lofi" else ((0, 2), (2, 2)):
                n = self.length(dur)
                for k, d in enumerate(triad):
                    self.add(epiano(hz(self.note(d, 0)), n) * env(n, 0.005, 0.9, 0.25, 0.12), at + start + k * 0.012, 0.13, (k - 1.5) * 0.3, 0.3)
        # bass
        if s >= 1:
            pattern = {"house": [(0.5, 0.4), (1.5, 0.4), (2.5, 0.4), (3.5, 0.4)], "synth": [(q / 2, 0.45) for q in range(8)], "lofi": [(0, 1.5), (2.5, 1)],
                       "pluck": [(0, 0.9), (1.5, 0.4), (2, 1.4)], "ambient": [(0, 4)]}[st]
            for start, dur in pattern:
                n = self.length(dur)
                sig = tone(hz(self.note(c, -2)), n, (1, 2, 3, 4), 1.3) * env(n, 0.4 if st == "ambient" else 0.006, 0.7, 0.55, 0.06)
                self.add(sig, at + start, 0.2 if st == "ambient" else 0.42, 0, 0.03, ducked=st == "house")
        # moving part
        if s >= 2 or st == "ambient":
            if st in ("synth", "house"):
                for q in range(16):
                    if st == "house" and q % 4 == 0:
                        continue
                    n = self.length(0.24)
                    d = triad[(q * 3 + bar) % 3] + 7 * (q % 4 == 2)
                    self.add(tone(hz(self.note(d, 1)), n, odd, 1.3) * env(n, 0.003, 0.09, 0.1, 0.03), at + q / 4, 0.12, 0.5 if q % 2 else -0.5, 0.35)
            elif st == "pluck":
                for q in range(8):
                    n = self.length(0.9)
                    self.add(tone(hz(self.note(triad[(0, 2, 1, 3, 2, 1, 3, 2)[q]], 1)), n, saw, 1.6) * env(n, 0.002, 0.16, 0.03, 0.05), at + q / 2, 0.17, (-0.4, 0.4)[q % 2], 0.3)
        # tune
        if s == 3 or (s == 2 and bar % 4 >= 2) or (st == "ambient" and bar % 2):
            for start, d in self.melody(bar):
                n = self.length(1.4)
                f = hz(self.note(d, 1))
                if st in ("synth", "house"):
                    sig = tone(f, n, saw, 1.35, 0.002) * env(n, 0.02, 0.5, 0.35, 0.2) * 0.15
                elif st == "ambient":
                    sig = (np.sin(2 * np.pi * f * np.arange(n) / SR) + 0.25 * np.sin(2 * np.pi * f * 3 * np.arange(n) / SR)) * env(n, 0.01, 0.6, 0.05, 0.4) * 0.2
                else:
                    sig = epiano(f, n) * env(n, 0.004, 0.5, 0.15, 0.2) * 0.2
                self.add(sig, at + start, 1, -0.15, 0.55)

    def master(self):
        n = int(2.4 * SR)
        fft = 1 << int(np.ceil(np.log2(self.n + n)))
        out = np.empty_like(self.dry)
        for ch in range(2):
            ir = self.rng.normal(size=n) * np.exp(-np.arange(n) / SR * 3.2)
            ir = lowpass(ir, 5200) / np.sqrt(np.sum(ir ** 2))
            wet = np.fft.irfft(np.fft.rfft(self.wet[ch], fft) * np.fft.rfft(ir, fft), fft)[: self.n]
            out[ch] = self.dry[ch] + wet * 0.8
        if self.style == "lofi":
            out = np.stack([lowpass(x, 5200) for x in out]) + self.rng.normal(size=out.shape) * 0.0012
        out = np.stack([highpass(x, 28) for x in out])
        out = np.tanh(out / np.percentile(np.abs(out), 99.5) * 0.85)
        fade = int(2.5 * SR)
        out[:, -fade:] *= np.linspace(1, 0, fade) ** 1.5
        return out / np.max(np.abs(out)) * 0.89


def slugify(title):
    return "".join(c if c.isalnum() else "-" for c in title.lower())


def main():
    OUT.mkdir(exist_ok=True)
    rows = []
    for seed, spec in enumerate(TRACKS, 11):
        title, artist, album, genre, mood, bpm = spec[:6]
        audio, slug = Song(spec, seed).render(), slugify(title)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", str(SR),
                        "-codec:a", "libmp3lame", "-b:a", "128k", "-metadata", f"title={title}", "-metadata", f"artist={artist}", "-metadata", f"album={album}", str(OUT / f"{slug}.mp3")],
                       input=audio.T.astype(np.float32).tobytes(), check=True)
        cells = np.array_split(np.abs(audio).max(axis=0), 96)
        level = np.array([np.sqrt(np.mean(c ** 2)) for c in cells])
        rows.append({"slug": slug, "title": title, "artist": artist, "album": album, "genre": genre, "mood": mood, "bpm": bpm, "file": f"{slug}.mp3",
                     "duration_ms": round(audio.shape[1] / SR * 1000), "peaks": [int(v) for v in np.round(level / level.max() * 100)]})
        print(title, rows[-1]["duration_ms"] // 1000, "s")
    by = lambda *moods: [r["slug"] for r in rows if r["mood"] in moods]  # noqa: E731
    stations = [
        {"slug": "campus-morning", "name": "First Bell", "description": "Bright tracks for getting to class.", "genre": "Upbeat", "track_slugs": by("upbeat")},
        {"slug": "campus-study", "name": "Reading Room", "description": "Quiet music that stays out of the way.", "genre": "Focus", "track_slugs": by("focus", "calm")},
        {"slug": "campus-night", "name": "After Curfew", "description": "Synths for the ride home.", "genre": "Night", "track_slugs": by("night", "calm")},
    ]
    (OUT / "library.json").write_text(json.dumps({"license": "Made for Musicly. Free to use (CC0).", "tracks": rows, "stations": stations}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
