# Krikbuzz Live

A real-time cricket match centre that a fan can keep open through a match: live scoreboard, ball-by-ball feed,
over predictions, leaderboard, fan chat and "Ask the match".

**Live app:** https://krikbuzz-django.onrender.com (free hosting: the first visit after a quiet spell is slow)

The `demo` match, India vs Australia, is a **simulation** that loops forever. All players are fictional.

## Tech stack

| Layer | Used |
|---|---|
| Web client (mobile-first) | React 19 with Vite, installable PWA |
| API | Django 5.2, Django REST Framework |
| Real-time | Django Channels (WebSockets) on Uvicorn |
| Storage | PostgreSQL (SQLite for local runs) |
| Scale-out | Redis pub/sub |
| AI | Groq (`openai/gpt-oss-20b`); Gemini or OpenRouter also supported |
| Deployment | Docker on Render; Docker Compose with Nginx |

## Architecture

```
React ──HTTP──▶ Django REST API ──▶ Postgres (users, balls, predictions, chat)
  ▲                   │ one transaction per ball
  └──WebSocket── Channels consumers + hub ◀── Redis pub/sub (or in-process) ◀── publish
                      ball simulator (one instance holds a lease)
                      commentary, summary, push: after publishing, never awaited
```

More detail is in [ARCHITECTURE.md](ARCHITECTURE.md).

## Requirements coverage

| | Requirement | How it works |
|---|---|---|
| M1 | Auth and roles | Email signup and login, hashed passwords, Bearer JWT. Roles `fan` and `admin` are read from the database on every request; signup cannot choose a role |
| M2 | Live feed | Every delivery is stored with an increasing `seq`. Runs, wickets, overs (legal balls only) and run rate |
| M3 | Realtime | WebSocket fan-out; reconnect with `since=<seq>` replays missed balls in order before live ones |
| M4 | Predictions | Buckets `0-5`, `6-10`, `11+`. Locked when the over starts, one per fan per over, 10 or 3 points, live leaderboard |
| M5 | Fan chat | Realtime, 5 messages per 10 s (429), word filter plus AI moderation (422) |
| M6 | AI | One commentary line per ball; grounded "Ask the match" (see below) |
| M7 | Quality | Responsive UI, loading, empty and error states, labelled controls, screen-reader announcements |
| G1 | Two instances | Redis pub/sub; checked with two server processes sharing Postgres and Redis |
| G2 | Innings summary | Short summary with 3 highlights when an innings ends |
| Bonus | Extras | Wicket push alerts, offline scorecard, voice "Ask the match" |

The ball simulator bowls every 2 seconds (never slower than 2.8), 20 overs a side.

Commentary comes from the AI while someone is watching and the provider's quota allows. Otherwise a built-in
template line is used, so no ball is left without commentary.

## Run locally

Needs Python 3.10+ and Node 22+.

```powershell
cd frontend
npm ci
npm run build
cd ..
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
.venv\Scripts\python run.py
```

On macOS or Linux use `.venv/bin/python`. Open http://localhost:3000.

For AI features, copy `.env.example` to `.env` and set `LLM_API_KEY`. Without it the app still runs, with
template commentary and rule-based answers.

Local admin: `admin@krikbuzz.local` / `admin12345`. Production requires its own `ADMIN_PASSWORD` and `SECRET_KEY`.

Two instances behind Nginx: set `SECRET_KEY` and `ADMIN_PASSWORD`, run `docker compose up --build`, open port 8080.

## Deploy

Push to GitHub, then in Render choose **New → Blueprint** and pick the repository. Enter `ADMIN_EMAIL`,
`ADMIN_PASSWORD` and `LLM_API_KEY`. The free web service sleeps when idle and the free database expires after 30 days.

## API contract

| Method and path | Auth | Result |
|---|---|---|
| `GET /api/health` | | `{"status":"ok"}` |
| `POST /api/auth/signup` `{email,password,name}` | | `{token,user}` |
| `POST /api/auth/login` `{email,password}` | | `{token,user}` |
| `GET /api/matches` | | match list |
| `GET /api/matches/:id/balls?since=<seq>` | | `{balls:[...]}` after `seq` |
| `WS /ws?matchId=<id>&since=<seq>` | | `ball` messages with increasing `seq` |
| `POST /api/matches/:id/predictions` `{innings,over,bucket}` | fan | 201; 409 if locked or repeated |
| `GET /api/matches/:id/leaderboard` | | ranked fans (`?scope=game` for this match) |
| `POST /api/matches/:id/chat` `{text}` | fan | 201; 422 abusive; 429 too fast |
| `POST /api/matches/:id/ask` `{question}` | fan | `{answer}` |
| `POST /api/matches/:id/simulate` `{balls}` | **admin** | bowls 1 to 36 balls |

Matches: `demo` (always live) and `nets` (moves only on `simulate`). The balls of the last 100 games are kept.

## Tests

```powershell
.venv\Scripts\python -m unittest discover -s backend/tests -t backend
.venv\Scripts\python scripts\loadtest.py http://localhost:3000 50 60
```

22 unit and contract tests cover scoring, auth and roles, replay, 50-client delivery, prediction locking,
chat limits, moderation and grounding. The same scoring rules in Python and JavaScript are compared when Node is present.

Load test results on one development machine (not over the internet):

| Clients | Worst delivery delay | Missed or reordered balls |
|---|---|---|
| 50, two instances | 13 ms | 0 |
| 500, one instance | 40 ms | 0 |
| 2,000, one instance | 212 ms | 0 |

## Walkthrough answers

**How does a reconnecting fan get missed balls?** The client sends the last `seq` it applied. The server starts
buffering live messages, reads everything after that `seq` from the database, sends it in order, then releases
the buffer, skipping duplicates.

**How is the AI stopped from inventing stats?** For questions, the model can only pick a question type; code
computes the answer from stored balls and refuses anything else. Commentary that contains an unsupported
number, event or player name is replaced by a template. This filter reduces invention but cannot catch every
descriptive phrase.

**What breaks first at 100,000 fans?** By estimate, chat fan-out (messages × fans), then reconnect and
leaderboard stampedes, then per-process socket limits. Next steps: batched and sharded chat, cached snapshots,
and many processes behind a load balancer.

## Known limits

- Fans can predict any over that has not started; the app offers the next one.
- The leaderboard is cached for up to one second and adds up points across games.
- Push alerts and voice have not been tested on a real device. Voice depends on browser speech recognition.

Fonts: Barlow, under the SIL Open Font License.