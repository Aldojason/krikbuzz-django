import asyncio
import logging
import re
from urllib.parse import parse_qs

from channels.generic.websocket import AsyncWebsocketConsumer

from . import runtime

log = logging.getLogger("match.ws")


class MatchConsumer(AsyncWebsocketConsumer):
    """/ws?matchId=<id>&since=<seq>"""

    channel_layer_alias = None  # fan-out is done by our hub, not a channel layer

    async def connect(self):
        self.joined = self.replaying = None
        query = parse_qs(self.scope["query_string"].decode())
        match_id = query.get("matchId", ["demo"])[0]
        raw = query.get("since", [""])[0]
        since = int(raw) if re.fullmatch(r"[0-9]{1,15}", raw) else None
        await self.accept()
        joined = await runtime.get().hub.join(self, match_id, since)
        if not joined:
            return await self.close(code=4004)
        channel, client, head = joined
        self.joined = (channel, client)
        self.replaying = asyncio.create_task(self._replay(channel, client, head, since))

    async def _replay(self, channel, client, head, since):
        try:
            await runtime.get().hub.replay(channel, client, head, since)
        except Exception:
            log.exception("replay failed")
            await self.close(code=1011)

    async def disconnect(self, code):
        if self.replaying:
            self.replaying.cancel()
        if self.joined:
            runtime.get().hub.leave(*self.joined)
