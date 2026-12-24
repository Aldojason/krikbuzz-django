"""Sliding-window limiter. Shared through Redis when scaled out."""
import threading
import time
import uuid

LUA = """
redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, ARGV[1] - ARGV[2])
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[3]) then return 0 end
redis.call('ZADD', KEYS[1], ARGV[1], ARGV[4])
redis.call('PEXPIRE', KEYS[1], ARGV[2])
return 1
"""


class Limiter:
    def __init__(self, redis=None):
        self.redis = redis
        self.hits = {}
        self.lock = threading.Lock()
        self.calls = 0

    def allow(self, key, limit, window_ms, now=None):
        now = int(time.time() * 1000) if now is None else now
        if self.redis:
            return self.redis.eval(LUA, 1, f"kb:rl:{key}", now, window_ms, limit, uuid.uuid4().hex) == 1
        with self.lock:
            self.calls += 1
            if self.calls % 1000 == 0:
                self.hits = {k: v for k, v in self.hits.items() if v and v[-1] > now - 60_000}
            recent = [t for t in self.hits.get(key, []) if t > now - window_ms]
            ok = len(recent) < limit
            if ok:
                recent.append(now)
            self.hits[key] = recent
            return ok
