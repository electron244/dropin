# Musicly

A campus music app: listen, build playlists, tune in to shared radio, post, chat and plan hangouts.
React and Vite on the front, FastAPI and SQLite on the back.

The full guide, with screenshots, is in `docs/Musicly Documentation.pdf`.

## Start on Windows

1. Install Python 3.10 or newer (tick **Add python.exe to PATH**) and Node.js 22 LTS or newer.
2. Double-click `setup.bat` once.
3. Double-click `start-demo.bat` to explore with fictional people, or `start.bat` for an empty app.
4. The app opens at http://localhost:5173. API documentation is at http://localhost:8010/docs.

Demo accounts: `mira_demo`, `arjun_demo`, `tara_demo`, `kabir_demo`, `noor_demo`, `dev_demo`, `lena_demo`. Password `demo-music-2026`.
Open a second browser (or a private window) as someone else to try chat.

## Start on macOS or Linux

```bash
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m uvicorn main:app --port 8010
# in a second terminal
cd frontend && npm install && npm run dev
```

## Where the music comes from

| Source | How |
| --- | --- |
| Bundled library | 10 original tracks, composed and rendered by `backend/tools/make_library.py`. Free to use (CC0). |
| Uploads | MP3, M4A, OGG, FLAC or WAV up to 20 MB, after the person confirms they have the rights. |
| Radio streams | Optional. List streams you may use in a JSON file and point `STATIONS_FILE` at it. |

A track whose file is missing is shown as unavailable. Nothing pretends to play. No streaming service is scraped and no outside key is needed.

## Configuration

Copy `backend/.env.example` to `backend/.env`. The file explains each setting. Set `COOKIE_SECURE=true` when you serve over HTTPS.

## Maintenance (run in `backend`)

| Command | What it does |
| --- | --- |
| `python manage.py migrate` | Updates the database. A SQLite file is backed up first. Also runs by itself at start. |
| `python manage.py add-campus "North College" --domain north.edu` | Adds a campus. With a domain, only matching emails can choose it. |
| `python manage.py reset-password USERNAME` | Sets a temporary password. |
| `python manage.py seed-demo` | Adds fictional people, only when there are no accounts. |

To back up, stop the API and copy the `backend/data` folder. It holds the database and all uploads.

## Tests

```bash
cd backend  && python -m pytest             # 42 tests
cd frontend && npm run lint && npm test && npm run build
python e2e/run.py                           # needs: pip install playwright
```

## Layout

```
backend/main.py, database.py, auth.py, models.py, schemas.py
backend/views.py            reply shapes and the shared privacy rules
backend/routers/            auth, users, music, playlists, posts, chats, hangouts, notifications, games
backend/library/            the bundled music            backend/alembic/  migrations
frontend/src/store/player.js     the audio engine       frontend/src/pages/  one file per screen
frontend/src/components/    MusicPlayer, Shell, Cover, Waveform and shared interface
e2e/run.py                  every main flow, in two or three real browsers at once
```

## Known limits

- Chat checks for new messages every 2.5 seconds instead of using a live socket.
- Rate limits live in memory, so run one API process.
- Email addresses are not verified, so a campus domain rule stops mistakes, not a determined impostor.
- There is no blocking, reporting or moderation. Add these before opening it to the public.
- Tap the Beat is timed on the player's device, so it only keeps personal bests.
- SQLite is what has been tested. PostgreSQL is supported by the code but has not been run.
