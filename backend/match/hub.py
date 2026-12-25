"""WebSocket fan-out. Per client: balls arrive in seq order, with no gaps and no duplicates.

All state is touched only on the event loop. Each client has its own outgoing queue, so a slow
phone never holds up anyone else; if its queue fills it is dropped and replays when it returns.
"""
import asyncio
import contextvars
import json
import logging

from channels.db import database_sync_to_async

from .models import Match
from .services import balls_since

log = logging.getLogger("match.hub")
PAGE = 500
MAX_QUEUED = 2000


class Client:
    def __init__(self, consumer):
        self.consumer = consumer
        self.last = 0
        self.pending = []  # live messages held while history is replayed
        self.queue = asyncio.Queue()
        self.writer = asyncio.create_task(self._write())
        self.closed = False

    async def _write(self):
        try:
            while True:
                await self.consumer.send(text_data=await self.queue.get())
        except asyncio.CancelledError:
            raise
        except Exception:
            self.closed = True

    def send(self, payload):
        if self.closed:
            return
        if self.queue.qsize() >= MAX_QUEUED:
            self.closed = True
            self.writer.cancel()
            asyncio.create_task(self.consumer.close(code=1013))
            return
        self.queue.put_nowait(payload)

    def deliver(self, message, payload):
        if message["type"] == "ball":
            if message["seq"] <= self.last:
                return
            self.last = message["seq"]
        self.send(payload)


class Channel:
    def __init__(self, match_id, last):
        self.match_id, self.last = match_id, last
        self.clients = set()
        self.inbox = asyncio.Queue()
        self.worker = None


@database_sync_to_async
def latest_seq(match_id):
    return Match.objects.filter(id=match_id).values_list("last_seq", flat=True).first()


@database_sync_to_async
def read_balls(match_id, since, limit=None):
    return balls_since(match_id, since, limit)


class Hub:
    def __init__(self, runtime):
        self.runtime = runtime
        self.channels = {}

    def count(self):
        return sum(len(c.clients) for c in self.channels.values())

    def receive(self, match_id, payload):
        channel = self.channels.get(match_id)
        if channel:
            channel.inbox.put_nowait(payload)

    def _fan_out(self, channel, message, payload):
        for client in list(channel.clients):
            if client.pending is not None:
                client.pending.append((message, payload))
            else:
                client.deliver(message, payload)

    async def _fill_gap(self, channel, up_to=None):
        for ball in await read_balls(channel.match_id, channel.last):
            if up_to and ball["seq"] >= up_to:
                break
            channel.last = ball["seq"]
            self._fan_out(channel, ball, json.dumps(ball))

    async def _work(self, channel):
        """One worker per match keeps the order stable."""
        while True:
            payload = await channel.inbox.get()
            try:
                if payload is None:  # reconcile: silence may mean a lost message
                    if (await latest_seq(channel.match_id)) > channel.last:
                        await self._fill_gap(channel)
                    continue
                message = json.loads(payload)
                if message["type"] == "ball":
                    if message["seq"] <= channel.last:
                        continue
                    if message["seq"] > channel.last + 1:
                        await self._fill_gap(channel, message["seq"])
                    channel.last = message["seq"]
                self._fan_out(channel, message, payload)
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("hub failed")

    async def reconcile(self):
        for channel in self.channels.values():
            if channel.clients:
                channel.inbox.put_nowait(None)
        if not self.runtime.redis_async:  # one process knows every viewer; with several, the number would be partial
            for channel in self.channels.values():
                self._fan_out(channel, {"type": "viewers"}, json.dumps({"type": "viewers", "count": len(channel.clients)}))
        if self.runtime.redis_async and self.count():
            await self.runtime.redis_async.set("kb:viewers", "1", ex=30)

    async def join(self, consumer, match_id, since):
        head = await latest_seq(match_id)
        if head is None:
            return None
        channel = self.channels.get(match_id)
        if not channel:
            channel = self.channels[match_id] = Channel(match_id, head)
            # The worker outlives the socket that created it, so it must not inherit that socket's context.
            channel.worker = contextvars.Context().run(asyncio.create_task, self._work(channel))
        client = Client(consumer)
        client.last = 0 if since is None else min(since, head)
        channel.clients.add(client)  # live messages buffer from this instant
        if self.runtime.redis_async and self.count() == 1:
            await self.runtime.redis_async.set("kb:viewers", "1", ex=30)
        return channel, client, head

    async def replay(self, channel, client, head, since):
        client.send(json.dumps({"type": "hello", "matchId": channel.match_id, "lastSeq": head}))
        if since is not None:
            while not client.closed:
                page = await read_balls(channel.match_id, client.last, PAGE)
                for ball in page:
                    client.deliver(ball, json.dumps(ball))
                if len(page) < PAGE:
                    break
                while client.queue.qsize() > MAX_QUEUED // 2 and not client.closed:
                    await asyncio.sleep(0.02)
        buffered, client.pending = client.pending, None  # no await from here: nothing can slip in between
        for message, payload in buffered:
            client.deliver(message, payload)
        client.send(json.dumps({"type": "synced", "seq": client.last}))

    def leave(self, channel, client):
        channel.clients.discard(client)
        client.closed = True
        client.writer.cancel()
