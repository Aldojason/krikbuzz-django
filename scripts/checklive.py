"""python scripts/checklive.py https://your-app.onrender.com
Tries each feature on a running app and prints PASS or FAIL. It creates one test fan, a few chat messages and a prediction."""
import asyncio
import getpass
import json
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx
import websockets

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000").rstrip("/")
WS = BASE.replace("http", "ws", 1)
failed = []


def report(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}{f'  ({detail})' if detail else ''}", flush=True)
    if not ok:
        failed.append(name)


def check(name, fn):
    try:
        ok, detail = fn()
    except Exception as error:  # one broken feature must not stop the others
        ok, detail = False, f"{type(error).__name__}: {error}"[:150]
    report(name, ok, detail)


http = httpx.Client(base_url=BASE, timeout=90)
email, password = f"check-{uuid.uuid4().hex[:8]}@example.com", uuid.uuid4().hex
state = {}


def auth():
    return {"authorization": f"Bearer {state.get('token', '')}"}


def post(path, body, headers=None):
    return http.post(path, json=body, headers=auth() if headers is None else headers)


def health():
    r = http.get("/api/health")
    return r.status_code == 200 and r.json() == {"status": "ok"}, f"HTTP {r.status_code}"


def pages():
    codes = [http.get(p).status_code for p in ("/", "/manifest.webmanifest", "/sw.js")]
    return codes == [200, 200, 200], f"page, manifest, service worker: {codes}"


def signup_login():
    made = post("/api/auth/signup", {"email": email, "password": password, "name": "Check Bot", "role": "admin"}, {})
    logged = post("/api/auth/login", {"email": email, "password": password}, {})
    state["token"] = logged.json().get("token", "")
    return made.status_code == 201 and made.json()["user"]["role"] == "fan" and bool(state["token"]), "role stays fan"


def roles():
    fan = post("/api/matches/demo/simulate", {"balls": 1}).status_code
    nobody = post("/api/matches/demo/simulate", {"balls": 1}, {}).status_code
    return (fan, nobody) == (403, 401), f"fan {fan}, logged out {nobody}"


def balls():
    head = next(m for m in http.get("/api/matches").json()["matches"] if m["id"] == "demo")["lastSeq"]
    since = max(0, head - 20)
    got = [b["seq"] for b in http.get(f"/api/matches/demo/balls?since={since}").json()["balls"]]
    state["head"] = head
    return bool(got) and got == list(range(since + 1, since + 1 + len(got))), f"{len(got)} balls in order"


async def listen():
    since = max(0, state["head"] - 10)
    seqs, live, texts = [], [], []
    async with websockets.connect(f"{WS}/ws?matchId=demo&since={since}", open_timeout=60) as sock:
        synced, end = False, time.monotonic() + 30
        while time.monotonic() < end:
            message = json.loads(await asyncio.wait_for(sock.recv(), 15))
            if message["type"] == "synced":
                synced = True
            elif message["type"] == "ball":
                seqs.append(message["seq"])
                if synced:
                    live.append(time.monotonic())
            elif message["type"] == "commentary":
                texts.append(message["source"])
    return since, seqs, live, texts


def realtime():
    since, seqs, live, texts = asyncio.run(listen())
    report("replay then live, no missed balls", seqs == list(range(since + 1, since + 1 + len(seqs))), f"{len(seqs)} balls")
    gap = max((b - a for a, b in zip(live, live[1:])), default=99)
    report("a ball at least every 3 seconds", len(live) >= 8 and gap < 3.5, f"{len(live)} live balls, longest gap {gap:.1f}s")
    report("commentary arrives for balls", bool(texts), f"{texts.count('ai')} AI, {texts.count('template')} template")
    report("commentary is AI-written", "ai" in texts, "" if "ai" in texts else "check the Groq key and look for 'llm http 429' in the log")


def predictions():
    snap = http.get("/api/matches/demo").json()
    window, overs = snap["prediction"], snap["innings"][-1]["overs"]
    body = {"innings": window["innings"], "over": min(window["over"] + 1, overs), "bucket": "6-10"}
    first, second = post("/api/matches/demo/predictions", body), post("/api/matches/demo/predictions", body)
    report("predict once per over", (first.status_code, second.status_code) == (201, 409), f"{first.status_code} then {second.status_code}")
    if window["over"] > 1 and window["game"] == snap["game"]:
        locked = post("/api/matches/demo/predictions", {**body, "over": window["over"] - 1}).status_code
        report("an over that has started is locked", locked == 409, f"HTTP {locked}")
    board = http.get("/api/matches/demo/leaderboard").json()["leaderboard"]
    report("leaderboard", isinstance(board, list), f"{len(board)} fans")


async def chat_broadcast():
    async with websockets.connect(f"{WS}/ws?matchId=demo", open_timeout=60) as sock:
        while json.loads(await asyncio.wait_for(sock.recv(), 15))["type"] != "synced":
            pass
        text = f"Great match! {uuid.uuid4().hex[:4]}"
        status = (await asyncio.to_thread(post, "/api/matches/demo/chat", {"text": text})).status_code
        end = time.monotonic() + 5
        while time.monotonic() < end:
            message = json.loads(await asyncio.wait_for(sock.recv(), 5))
            if message.get("text") == text:
                return status == 201, "delivered live"
    return False, f"HTTP {status}, not received on the socket"


def moderation():
    status = post("/api/matches/demo/chat", {"text": "you are an idiot"}).status_code
    return status == 422, f"HTTP {status}"


def rate_limit():
    time.sleep(11)  # start with a fresh 10 second window
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda i: post("/api/matches/demo/chat", {"text": f"Come on! {i}"}).status_code, range(8)))
    return codes.count(429) == 3, f"8 sent at once: {codes.count(201)} accepted, {codes.count(429)} refused"


def ask():
    good = post("/api/matches/demo/ask", {"question": "Who is the top scorer?"}).json()["answer"]
    bad = post("/api/matches/demo/ask", {"question": "Who will win the next World Cup?"}).json()["answer"]
    print(f"      top scorer answer: {good}")
    return not good.startswith("I can't") and bad.startswith("I can't"), "answers from data, refuses the rest"


def admin():
    admin_email = input("Admin email to test simulate (Enter to skip): ").strip()
    if not admin_email:
        return
    secret = getpass.getpass("Admin password (not shown): ")
    token = post("/api/auth/login", {"email": admin_email, "password": secret}, {}).json().get("token", "")
    if not token:
        return report("admin can simulate", False, "login refused: use the ADMIN_EMAIL and ADMIN_PASSWORD from Render's Environment tab")
    status = post("/api/matches/nets/simulate", {"balls": 1}, {"authorization": f"Bearer {token}"}).status_code
    report("admin can simulate", status == 200, f"HTTP {status}")


print(f"Checking {BASE} (a sleeping free server can take a minute to wake)\n")
check("health", health)
if failed:
    sys.exit("The app is not responding, so nothing else was tried.")
check("app pages load", pages)
check("sign up and log in", signup_login)
check("admin-only routes are protected", roles)
check("balls since a sequence number", balls)
for name, step in (("realtime", realtime), ("predictions", predictions)):
    try:
        step()
    except Exception as error:
        report(name, False, f"{type(error).__name__}: {error}"[:150])
check("chat reaches other fans", lambda: asyncio.run(chat_broadcast()))
check("abusive chat is blocked", moderation)
check("chat rate limit", rate_limit)
check("ask the match", ask)
try:
    admin()
except Exception as error:
    report("admin can simulate", False, type(error).__name__)

print(f"\n{'All checks passed.' if not failed else f'{len(failed)} failed: ' + ', '.join(failed)}")
print("Check by hand: the screens, offline scorecard, wicket alerts, voice, and the innings summary.")