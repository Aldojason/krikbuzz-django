"""Everything that lives as long as the process: the bus, the hub, the ticker and the commentary batcher."""
import asyncio
import contextvars
import json
import logging
import uuid
from datetime import timedelta

from channels.db import database_sync_to_async
from django.conf import settings
from django.db import IntegrityError, close_old_connections
from django.db.models import Q
from django.utils import timezone

from . import push
from .auth import seed_admin
from .commentary import SYSTEM, facts, is_grounded, template_line
from .hub import Hub
from .llm import Llm
from .models import Ball, Lease, Match, Summary
from .ratelimit import Limiter
from .services import bowl_one, leaderboard, seed_matches
from .summary import build_summary

log = logging.getLogger("match")


class Runtime:
    def __init__(self):
        self.llm = Llm(**settings.LLM)
        self.instance = uuid.uuid4().hex
        self.redis = self.redis_async = None
        if settings.REDIS_URL:
            import redis
            import redis.asyncio

            self.redis = redis.Redis.from_url(settings.REDIS_URL, socket_timeout=2)
            self.redis_async = redis.asyncio.Redis.from_url(settings.REDIS_URL)
        self.limiter = Limiter(self.redis)
        self.boards = {}  # match_id -> (expires, rows)
        self.hub = Hub(self)
        self.loop = None
        self.tasks = []
        self.queue = []  # balls waiting for AI commentary

    # ---------- bus ----------
    def publish(self, match_id, message):
        """Safe to call from any thread."""
        payload = json.dumps(message, separators=(",", ":"))
        if message["type"] == "leaderboard":
            self.boards.pop(match_id, None)
        if self.redis:
            try:
                self.redis.publish(f"kb:match:{match_id}", payload)
            except Exception as error:  # the hub's reconcile loop repairs a lost ball
                log.warning("redis publish failed: %s", type(error).__name__)
        elif self.loop:
            self.loop.call_soon_threadsafe(self.hub.receive, match_id, payload)

    async def _listen(self):
        while True:
            try:
                pubsub = self.redis_async.pubsub()
                await pubsub.psubscribe("kb:match:*")
                async for item in pubsub.listen():
                    if item["type"] == "pmessage":
                        match_id = item["channel"].decode()[len("kb:match:"):]
                        payload = item["data"].decode()
                        if payload.startswith('{"type":"leaderboard"'):
                            self.boards.pop(match_id, None)
                        self.hub.receive(match_id, payload)
            except asyncio.CancelledError:
                raise
            except Exception as error:
                log.warning("redis subscribe failed: %s", type(error).__name__)
                await asyncio.sleep(1)

    def board(self, match_id):
        """One query serves everyone who asks within a second of each other."""
        now = timezone.now()
        hit = self.boards.get(match_id)
        if hit and hit[0] > now:
            return hit[1]
        rows = leaderboard(match_id)
        self.boards[match_id] = (now + timedelta(seconds=1), rows)
        return rows

    # ---------- one ball ----------
    def play(self, match_id):
        """Bowl and publish. Everything slow happens afterwards, off the ball's path."""
        out = bowl_one(match_id, settings.DEMO_OVERS)
        if not out:
            return None
        message, innings, state = out["message"], out["innings"], out["state"]
        self.publish(match_id, message)
        if self.loop:
            # A clean context: tasks started there must not inherit this thread's database executor.
            self.loop.call_soon_threadsafe(self._after_ball, message, innings, state["game"], state["result"],
                                           context=contextvars.Context())
        if out["scored"]:
            self.publish(match_id, {"type": "leaderboard", "matchId": match_id})
        if message["innings"] == 1 and len(innings["order"]) == 2 and innings["legalBalls"] <= 1 and innings["runs"] <= 7:
            Ball.objects.filter(match_id=match_id, game__lte=state["game"] - settings.KEEP_GAMES).delete()
        return message

    def _after_ball(self, ball, innings, game, result):
        if self.llm.enabled and self._has_viewers():
            self.queue.append(ball)
            while len(self.queue) > 16:  # never fall behind: the oldest get a template
                self._spawn(self._in_db(self._save_commentary, self.queue[0], template_line(self.queue.pop(0)), "template"))
        else:  # no key, or nobody watching: save the free quota
            self._spawn(self._in_db(self._save_commentary, ball, template_line(ball), "template"))
        if ball["wicket"]:
            self._spawn(self._in_db(push.send_wicket, ball))
        if innings["complete"]:
            self._spawn(self._summarise(ball["matchId"], game, innings, result))

    def _has_viewers(self):
        if self.redis:
            try:
                return bool(self.redis.exists("kb:viewers"))
            except Exception:
                return False
        return self.hub.count() > 0

    async def _in_db(self, fn, *args):
        try:
            await database_sync_to_async(fn)(*args)
        except Exception:
            log.exception("background task failed")

    def _spawn(self, coroutine):
        task = self.loop.create_task(coroutine)
        self.tasks.append(task)
        task.add_done_callback(lambda t: self.tasks.remove(t) if t in self.tasks else None)

    def _save_commentary(self, ball, text, source):
        Ball.objects.filter(match_id=ball["matchId"], seq=ball["seq"]).update(commentary=text, commentary_source=source)
        self.publish(ball["matchId"], {"type": "commentary", "matchId": ball["matchId"], "ballSeq": ball["seq"], "text": text, "source": source})

    async def flush_commentary(self):
        batch, self.queue = self.queue[:8], self.queue[8:]
        if not batch:
            return
        prompt = json.dumps([{"id": i, **facts(b)} for i, b in enumerate(batch)])
        # The model call runs in its own thread so it never delays the database thread.
        reply = await asyncio.to_thread(self.llm.json, SYSTEM, prompt, 6, 1200)
        lines = {}
        if isinstance(reply, dict) and isinstance(reply.get("lines"), list):
            lines = {l["id"]: l.get("text") for l in reply["lines"] if isinstance(l, dict) and isinstance(l.get("id"), int)}
        for i, ball in enumerate(batch):
            text = lines.get(i)
            ok = is_grounded(text, ball)
            await self._in_db(self._save_commentary, ball, text if ok else template_line(ball), "ai" if ok else "template")

    async def _summarise(self, match_id, game, innings, result):
        data = await asyncio.to_thread(build_summary, self.llm, game, innings, result)

        def save():
            try:
                Summary.objects.create(match_id_ref=match_id, game=game, innings=innings["innings"], data=data)
            except IntegrityError:
                return
            self.publish(match_id, {"type": "summary", "matchId": match_id, **data})

        await self._in_db(save)

    # ---------- background loops ----------
    def _take_lease(self):
        """One instance drives the demo; another takes over if it stops."""
        now = timezone.now()
        until = now + timedelta(seconds=settings.TICK_SECONDS * 1.4)
        if Lease.objects.filter(Q(holder=self.instance) | Q(expires__lt=now), name="simulator").update(holder=self.instance, expires=until):
            return True
        try:
            Lease.objects.create(name="simulator", holder=self.instance, expires=until)
            return True
        except IntegrityError:
            return False

    def _tick_once(self):
        close_old_connections()
        if self._take_lease():
            for match_id in Match.objects.filter(auto=True).values_list("id", flat=True):
                self.play(match_id)

    async def _every(self, seconds, job):
        next_at = self.loop.time() + seconds
        while True:
            await asyncio.sleep(max(0, next_at - self.loop.time()))
            next_at = max(next_at + seconds, self.loop.time())
            try:
                await job()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("background loop failed")

    async def start(self):
        self.loop = asyncio.get_running_loop()
        await database_sync_to_async(seed_matches)(settings.DEMO_OVERS)
        await database_sync_to_async(seed_admin)()
        self.tasks.append(self.loop.create_task(self._every(1.0, self.hub.reconcile)))
        if self.redis_async:
            self.tasks.append(self.loop.create_task(self._listen()))
        if self.llm.enabled:
            self.tasks.append(self.loop.create_task(self._every(settings.LLM["batch_seconds"], self.flush_commentary)))
        if settings.AUTO_SIMULATE:
            self.tasks.append(self.loop.create_task(self._every(settings.TICK_SECONDS, database_sync_to_async(self._tick_once))))

    async def stop(self):
        for task in list(self.tasks):
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)


_instance = None


def get():
    global _instance
    if _instance is None:
        _instance = Runtime()
    return _instance


async def start():
    await get().start()


async def stop():
    await get().stop()
