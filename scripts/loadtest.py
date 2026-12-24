"""python scripts/loadtest.py https://your-app [clients] [seconds] [more base URLs...]
Checks that every ball reaches every client, in order, and times the spread. A fifth disconnect mid-run and rejoin."""
import asyncio
import json
import sys
import time
import urllib.request

import websockets


async def main():
    args = sys.argv[1:] + ["http://localhost:3000", "50", "60"][len(sys.argv) - 1:]
    first, count, seconds, *others = args
    bases, count, seconds = [first, *others], int(count), int(seconds)
    with urllib.request.urlopen(f"{first}/api/matches", timeout=90) as response:
        head = next(m for m in json.load(response)["matches"] if m["id"] == "demo")["lastSeq"]
    got = [[] for _ in range(count)]
    seen = {}  # seq -> [(arrival ms, server ms)]
    ready = asyncio.Semaphore(100)

    async def client(i, until, pause_at=None):
        while True:
            since = got[i][-1] if got[i] else head
            url = f"{bases[i % len(bases)].replace('http', 'ws', 1)}/ws?matchId=demo&since={since}"
            async with ready:
                sock = await websockets.connect(url, open_timeout=60)
            synced = 0
            stop = min(until, pause_at or until)
            try:
                while (left := stop - time.monotonic()) > 0:
                    message = json.loads(await asyncio.wait_for(sock.recv(), left))
                    now = time.time() * 1000
                    if message["type"] == "synced":
                        synced = now
                    elif message["type"] == "ball":
                        got[i].append(message["seq"])
                        # Replayed balls are history; only balls bowled after catching up count towards delay.
                        if synced and message["ts"] > synced:
                            seen.setdefault(message["seq"], []).append((now, message["ts"]))
            except asyncio.TimeoutError:
                pass
            finally:
                sock.transport.abort()
            if not pause_at or stop == until:
                return
            pause_at = None
            await asyncio.sleep(8)

    now = time.monotonic()
    until = now + seconds
    print(f"{count} clients on {', '.join(bases)} for {seconds}s", flush=True)
    await asyncio.gather(*[client(i, until, now + seconds / 3 if i % 5 == 0 else None) for i in range(count)])

    latest = min(g[-1] if g else 0 for g in got)
    bad = sum([x for x in g if x <= latest] != list(range(head + 1, latest + 1)) for g in got)
    spread = sorted(max(a for a, _ in v) - min(a for a, _ in v) for v in seen.values() if len(v) == count)
    # Uses the server's timestamp, so it includes any clock difference between the two machines.
    delay = sorted(a - t for v in seen.values() for a, t in v)

    def pct(values, p):
        return round(values[min(len(values) - 1, int(len(values) * p))]) if values else None

    print(f"balls checked per client: {latest - head}; clients with a gap, duplicate or reorder: {bad}; reconnected: {len(range(0, count, 5))}")
    print(f"first-to-last client spread, ms: p50 {pct(spread, 0.5)}, max {pct(spread, 1)} ({len(spread)} balls)")
    print(f"server-to-client delay, ms: p50 {pct(delay, 0.5)}, p99 {pct(delay, 0.99)}, max {pct(delay, 1)}")
    sys.exit(0 if not bad and delay and delay[-1] < 1000 else 1)


asyncio.run(main())
