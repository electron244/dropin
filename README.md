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

```text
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

## Architecture Overview

![DropIn Architecture Diagram](./electron244-dropin-diagram.png)

DropIn follows a modular three-layer architecture connecting the React frontend to the Python backend and a central SQLite database.

### 1. App & Session
- **Campus Listener → React App (`App.jsx`):** Serves as the entry point where users explore music and navigate between the music experience and campus social features.
- **Authentication (`Auth.jsx`):** Handles sign-in and user registration before granting access to authenticated features.
- **Session Management (`UserContext.jsx`):** Starts and maintains the active user session across the app.
- **API Client (`client.js`):** Centralizes outgoing authenticated requests from the frontend to the backend routes, syncing playback, loading social data, and triggering music actions.

### 2. Music
- **Frontend Playback:**
  - `Music.jsx` renders the music page and launches track playback.
  - `MusicPlayer.jsx` manages the active player UI and connects to playback logic.
  - `player.js` updates and tracks current playback state.
  - `queue.js` handles selecting and advancing to the next track in the queue.
- **Backend & Persistence:**
  - `music.py` exposes the music API routes that receive requests from the frontend.
  - `models.py` defines the data models used to read track information.
  - `views.py` applies core music business logic.
  - `library.py` syncs the music library state.
  - `database.py` manages reading and writing application state to the SQLite database.

### 3. Campus Features
- **Messaging:** `ChatInterface.jsx` sends messages to `chats.py`, which stores them in the SQLite database and supports user notifications.
- **Social Posts:** `pages/` and `posts.jsx` handle creating and displaying social updates, routing requests through `posts.py` to persist posts in SQLite.
- **Hangouts & Users:** `hangouts.py` coordinates hangout plans and stores them in the database, while `users.py` resolves user details across campus features.

### Data Flow Summary
1. A user authenticates through `Auth.jsx`, initializes a session in `UserContext.jsx`, and makes requests through `client.js`.
2. Music actions route through `music.py` to `models.py`, `views.py`, and `library.py`, while playback state and track queueing stay synchronized on the frontend (`player.js`, `queue.js`).
3. Social interactions (chats, posts, hangouts) route through their dedicated backend modules (`chats.py`, `posts.py`, `hangouts.py`, `users.py`), with all persistent data stored in SQLite via `database.py`.
