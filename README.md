# Krikbuzz Live (React + Django)

A real-time cricket match centre: live scoreboard, ball-by-ball feed, over predictions with a leaderboard,
moderated fan chat and "Ask the match". The `demo` match, India vs Australia, is a simulation that plays itself forever. All players are fictional.

React (Vite) on the front; Django, Django REST Framework and Django Channels on Uvicorn behind it.

## Run it

Needs Python 3.10 or later. The React app is already built in `frontend/dist` in the zip.

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows.  macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
python run.py                 # http://localhost:3000
```

`run.py` reads `.env` (see `.env.example`) and creates the database. Locally the admin is
`admin@krikbuzz.local` / `admin12345`.

## Change the React app

Needs Node 22 or later. Also needed once after a fresh `git clone`, because the build is not committed.

```bash
cd frontend
npm ci
npm run build                 # then restart run.py
npm run dev                   # or: live reload on :5173, with run.py running in another terminal
```

## Test

```bash
python -m unittest discover -s backend/tests -t backend
python scripts/loadtest.py http://localhost:3000 50 60
```

## Deploy (Render, Singapore)

1. Push this folder to GitHub.
2. In Render: New → Blueprint → pick the repository (`render.yaml`).
3. Enter `ADMIN_EMAIL`, `ADMIN_PASSWORD` and `LLM_API_KEY`.
4. Point an uptime monitor at `/api/health` every 10 minutes; the free service sleeps when idle.
5. Run the load test against the live address.

The free Render database expires after 30 days. Two instances with Redis: set `SECRET_KEY` and
`ADMIN_PASSWORD`, run `docker compose up --build`, and open port 8080.

## API

| Method and path | Auth | Notes |
|---|---|---|
| `GET /api/health` | | `{"status":"ok"}` |
| `POST /api/auth/signup`, `/login` | | returns `{token, user}` |
| `GET /api/matches`, `/api/matches/:id` | | list; snapshot with scorecard and recent balls |
| `GET /api/matches/:id/balls?since=` | | every retained ball after `seq` |
| `POST /api/matches/:id/predictions` | fan | `{innings, over, bucket}`; 409 if locked or repeated |
| `GET /api/matches/:id/leaderboard` | | |
| `GET`/`POST /api/matches/:id/chat` | post: fan | 422 abusive, 429 over 5 per 10 s |
| `POST /api/matches/:id/ask` | fan | `{question}` → `{answer}` |
| `POST /api/matches/:id/simulate` | **admin** | `{balls: 1..36}` |
| `WS /ws?matchId=&since=` | | `hello`, `ball`, `synced`, `commentary`, `chat`, `leaderboard`, `summary` |

Wicket alerts need HTTPS. Voice questions need a browser with speech recognition.
Fonts: Barlow (SIL Open Font License). Design notes are in [ARCHITECTURE.md](ARCHITECTURE.md).
