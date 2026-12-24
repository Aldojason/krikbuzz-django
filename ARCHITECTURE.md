# Architecture

```
React ───HTTP──▶ Django REST API ──▶ Postgres or SQLite (users, balls, predictions, chat)
   ▲                  │ one transaction per ball
   └──WebSocket── Channels consumers + hub ◀── Redis pub/sub (or in-process) ◀── publish
                      simulator (one instance holds a lease row)
                      commentary / summary / push: after publish, never awaited
```

## One ball
`bowl_one` locks the match row, takes `last_seq + 1`, inserts the ball, updates the scorecard state and scores
predictions, all in one transaction. Only then is it published. `scoring.py` on the server and `scoring.js` in the
browser implement the same rules; a test compares them over eight simulated games.

The ticker and commentary batcher are asyncio tasks inside the Uvicorn process, started by the ASGI lifespan.
The hub is our own rather than a Channels group layer: each socket has its own queue and replay position,
which is what guarantees order and no gaps.

## How does a reconnecting fan get missed balls?
1. The client remembers the last `seq` it applied and connects with `since=<seq>`.
2. The hub registers the socket first, buffering anything that arrives live.
3. It reads balls after `since` from the database, in pages, and sends them in order.
4. It flushes the buffer, skipping any `seq` already sent, then sends `synced`.

Registering before reading closes the gap between history and live; the `seq` check removes the overlap.
If Redis drops a message, the next ball reveals the jump, and a once-a-second check covers silence; both refill
from the database. A client too slow to drain its socket is disconnected and replays on return.
Reconnects use exponential backoff with jitter.

## How is the AI stopped from inventing stats?
- **Ask the match:** the model never writes an answer. Rules match the question to one of a fixed set of intents;
  if they cannot, the model may only pick an intent name. Player, team and over come from our parser. Code computes
  the answer from stored balls. Anything else gets a fixed refusal. The trade-off is that unusual phrasing is
  refused, and without a key only the rules apply.
- **Commentary:** the model sees one ball's fields. Its line is rejected if it contains a number not in those fields,
  claims a six, four or wicket that did not happen, mentions milestones or records, or names another player.
  Rejected lines are replaced by a template. This is a filter, not a proof: invented colour without numbers or
  names ("through the covers") can still get through.
- **Summaries:** highlights are computed by code; the model's two sentences are dropped if they contain a new number.
- **Moderation:** a word filter first, then the model. If the model is slow or down, the filter alone decides.

## What breaks first at 100,000 fans?
Measured on a 2-core container over loopback, which says nothing about internet latency:

| Clients | Worst server-to-client delay | Server memory |
|---|---|---|
| 50 (two instances) | 13 ms | |
| 500 (one instance) | 40 ms | 117 MB |
| 2,000 (one instance) | 212 ms | 168 MB |

In the order I expect trouble (estimates beyond 2,000 are not measured):
1. **Chat fan-out.** It costs messages × fans. 100 messages a second to 100,000 fans is 10 million sends a second.
   Fix: sharded rooms, batching every 500 ms, showing each fan a sample.
2. **Stampedes.** A deploy or network blip reconnects everyone, with a snapshot and replay query each. The end of
   an over triggers leaderboard requests. Today: jittered backoff and a 1 s leaderboard cache.
   Next: serve recent balls and snapshots from memory or Redis, push the top ten over the socket, add a CDN.
3. **Single-threaded fan-out.** Each process writes to its sockets one by one. Python is slower at this than the Node version was. Plan for about
   5 thousand sockets per process, so 20 or more processes behind a load balancer. Redis carries each ball once per instance.
4. **Postgres writes** for predictions near the lock. Fix: queue them and write in batches.

Also: rate limits are per instance without Redis, and each instance runs its own leaderboard cache.
