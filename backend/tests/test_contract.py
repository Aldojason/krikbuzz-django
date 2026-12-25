"""Black-box tests of the required HTTP and WebSocket contract against a real server process."""
import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path

import httpx
import websockets

ROOT = Path(__file__).resolve().parents[2]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.port = free_port()
        env = {**os.environ, "PORT": str(cls.port), "AUTO_SIMULATE": "false", "SECRET_KEY": "test-secret-key-that-is-long-enough-000",
               "ADMIN_EMAIL": "admin@test.dev", "ADMIN_PASSWORD": "admin-password", "SQLITE_PATH": str(Path(cls.tmp.name) / "t.sqlite3"),
               "DATABASE_URL": os.environ.get("TEST_DATABASE_URL", ""), "REDIS_URL": "", "LLM_API_KEY": "", "APP_ENV": "test"}
        # An empty value would let .env fill it in, so give the key a value that disables the model.
        env.update(LLM_PROVIDER="none")
        cls.env = env
        cls.log = open(Path(cls.tmp.name) / "server.log", "w+", encoding="utf-8")
        cls.server = subprocess.Popen([sys.executable, str(ROOT / "run.py")], env=env, stdout=subprocess.DEVNULL, stderr=cls.log)
        cls.http = httpx.Client(base_url=f"http://127.0.0.1:{cls.port}", timeout=10)
        for _ in range(200):
            try:
                if cls.http.get("/api/health").status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.1)
        else:
            cls.server.kill()
            raise RuntimeError("server did not start")
        cls.admin = cls.post_cls("/api/auth/login", {"email": "admin@test.dev", "password": "admin-password"}).json()["token"]

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(timeout=10)
        cls.http.close()
        cls.log.seek(0)
        errors = cls.log.read()
        cls.log.close()
        cls.tmp.cleanup()
        if "Traceback" in errors:  # a crashed background task must not pass silently
            raise AssertionError(f"the server logged errors:\n{errors[-3000:]}")

    @classmethod
    def post_cls(cls, path, body, token=None):
        return cls.http.post(path, json=body, headers={"authorization": f"Bearer {token}"} if token else {})

    def post(self, path, body, token=None):
        return self.post_cls(path, body, token)

    def fan(self, name="Fan"):
        return self.post("/api/auth/signup", {"email": f"{uuid.uuid4().hex[:12]}@test.dev", "password": "secret123", "name": name}).json()

    def simulate(self, balls=1, match="demo"):
        response = self.post(f"/api/matches/{match}/simulate", {"balls": balls}, self.admin)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["balls"]

    def all_balls(self, match="demo", since=0):
        return self.http.get(f"/api/matches/{match}/balls", params={"since": since}).json()["balls"]

    def ws(self, query):
        return websockets.connect(f"ws://127.0.0.1:{self.port}/ws?{query}")

    @staticmethod
    async def until(sock, done, timeout=3):
        messages = []
        while not done(messages):
            messages.append(json.loads(await asyncio.wait_for(sock.recv(), timeout)))
        return messages

    def test_health(self):
        self.assertEqual(self.http.get("/api/health").json(), {"status": "ok"})

    def test_auth_and_roles(self):
        email = f"{uuid.uuid4().hex[:10]}@test.dev"
        made = self.post("/api/auth/signup", {"email": email, "password": "secret123", "name": "Asha", "role": "admin"})
        self.assertEqual((made.status_code, made.json()["user"]["role"]), (201, "fan"))
        self.assertNotIn("password", made.json()["user"])
        self.assertEqual(self.post("/api/auth/signup", {"email": email, "password": "secret123", "name": "Asha"}).status_code, 409)
        self.assertEqual(self.post("/api/auth/login", {"email": email, "password": "wrong-one"}).status_code, 401)
        self.assertIn("token", self.post("/api/auth/login", {"email": email.upper(), "password": "secret123"}).json())
        token = made.json()["token"]
        self.assertEqual(self.post("/api/matches/demo/simulate", {}).status_code, 401)
        self.assertEqual(self.post("/api/matches/demo/simulate", {}, token).status_code, 403)
        self.assertEqual(self.post("/api/matches/demo/simulate", {}, "forged.token.here").status_code, 401)

    def test_bad_input_is_rejected_cleanly(self):
        self.assertEqual(self.http.get("/api/matches/demo/balls?since=%C2%B2").status_code, 400)
        self.assertEqual(self.post("/api/auth/signup", {"email": "a@b.co", "password": "secret123", "name": "x\x00y"}).status_code, 400)
        self.assertEqual(self.post("/api/auth/login", {"email": "a@b.co", "password": "x" * 20000}).status_code, 413)

    def test_balls_since(self):
        self.simulate(5)
        balls = self.all_balls()
        self.assertEqual([x["seq"] for x in balls], list(range(1, len(balls) + 1)))
        self.assertEqual(self.all_balls(since=4)[0]["seq"], 5)
        self.assertEqual(self.http.get("/api/matches/nope/balls").status_code, 404)

    def test_replay_then_live_without_gaps(self):
        self.simulate(1)
        head = self.all_balls()[-1]["seq"]
        self.simulate(20)

        async def run():
            playing = asyncio.create_task(asyncio.to_thread(self.simulate, 15))  # balls land during the replay
            async with self.ws(f"matchId=demo&since={head}") as sock:
                got = await self.until(sock, lambda m: sum(x["type"] == "ball" for x in m) >= 35)
            await playing
            return [x["seq"] for x in got if x["type"] == "ball"]

        self.assertEqual(asyncio.run(run()), list(range(head + 1, head + 36)))

    def test_fifty_clients_get_a_ball_within_a_second(self):
        self.simulate(1)
        head = self.all_balls()[-1]["seq"]

        async def run():
            socks = await asyncio.gather(*[self.ws(f"matchId=demo&since={head}") for _ in range(50)])
            await asyncio.gather(*[self.until(s, lambda m: any(x["type"] == "synced" for x in m)) for s in socks])
            started = time.monotonic()
            await asyncio.to_thread(self.simulate, 1)
            await asyncio.gather(*[self.until(s, lambda m: any(x["type"] == "ball" for x in m), 1) for s in socks])
            elapsed = time.monotonic() - started
            await asyncio.gather(*[s.close() for s in socks])
            return elapsed

        self.assertLess(asyncio.run(run()), 1.0)

    def test_commentary_follows_each_ball(self):
        ball = self.simulate(1)[0]
        time.sleep(0.5)
        self.assertTrue(self.all_balls(since=ball["seq"] - 1)[0]["commentary"])

    def test_background_ticker_bowls_and_adds_commentary(self):
        port = free_port()
        env = {**self.env, "PORT": str(port), "AUTO_SIMULATE": "true", "TICK_MS": "200", "SQLITE_PATH": str(Path(self.tmp.name) / "tick.sqlite3"), "DATABASE_URL": ""}
        server = subprocess.Popen([sys.executable, str(ROOT / "run.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        try:
            balls = []
            for _ in range(100):
                time.sleep(0.2)
                try:
                    balls = httpx.get(f"http://127.0.0.1:{port}/api/matches/demo/balls?since=0").json()["balls"]
                except httpx.HTTPError:
                    continue
                if len(balls) >= 15 and all(x["commentary"] for x in balls[:10]):
                    break
            self.assertGreaterEqual(len(balls), 15)
            self.assertTrue(all(x["commentary"] for x in balls[:10]))
        finally:
            server.terminate()
            errors = server.communicate(timeout=10)[1]
        self.assertNotIn("Traceback", errors)

    def test_predictions(self):
        viewer = self.fan("Predictor")
        self.simulate(1, "nets")

        def predict(over, bucket="6-10", token=viewer["token"]):
            return self.post("/api/matches/nets/predictions", {"innings": 1, "over": over, "bucket": bucket}, token)

        self.assertEqual(predict(1).status_code, 409, "the current over is locked")
        self.assertEqual(predict(2, "7").status_code, 400)
        self.assertEqual(predict(2, token=None).status_code, 401)
        self.assertEqual(predict(2).status_code, 201)
        self.assertEqual(predict(2, "0-5").status_code, 409)
        balls = []
        while not any(x["over"] == 2 and x["overComplete"] for x in balls):
            self.simulate(1, "nets")
            balls = self.all_balls("nets")
        runs = sum(x["runsBat"] + x["extraRuns"] for x in balls if x["over"] == 2)
        row = next(r for r in self.http.get("/api/matches/nets/leaderboard").json()["leaderboard"] if r["userId"] == viewer["user"]["id"])
        self.assertEqual(row["points"], 10 if 6 <= runs <= 10 else 3)
        mine = self.http.get("/api/matches/nets/me", headers={"authorization": f"Bearer {viewer['token']}"}).json()
        self.assertEqual((mine["points"], mine["predictions"]), (row["points"], 1))
        this_game = self.http.get("/api/matches/nets/leaderboard?scope=game").json()["leaderboard"]
        self.assertTrue(any(r["userId"] == viewer["user"]["id"] for r in this_game))
        self.assertEqual(self.http.get("/api/matches/nets/me").status_code, 401)

    def test_chat(self):
        token = self.fan("Chatter")["token"]

        def send(text):
            return self.post("/api/matches/demo/chat", {"text": text}, token).status_code

        async def run():
            async with self.ws("matchId=demo") as sock:
                await self.until(sock, lambda m: any(x["type"] == "synced" for x in m))
                self.assertEqual(await asyncio.to_thread(send, "What a shot!"), 201)
                await self.until(sock, lambda m: any(x.get("text") == "What a shot!" for x in m))

        asyncio.run(run())
        self.assertEqual(send("you are an idiot"), 422)
        self.assertEqual([send(t) for t in ("two", "three", "four")], [201, 201, 201])
        self.assertEqual(send("six"), 429)

    def test_ask(self):
        token = self.fan()["token"]
        self.simulate(1)
        response = self.post("/api/matches/demo/ask", {"question": "who is the top scorer?"}, token)
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.json()["answer"], str)
        self.assertEqual(self.post("/api/matches/demo/ask", {"question": ""}, token).status_code, 400)


if __name__ == "__main__":
    unittest.main()
