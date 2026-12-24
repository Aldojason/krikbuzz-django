"""One ASGI app: HTTP to Django, WebSockets to Channels, and a lifespan hook that runs the background tasks."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "krikbuzz.settings")
django_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402  (Django must be set up first)
from django.urls import path  # noqa: E402

from match import runtime  # noqa: E402
from match.consumers import MatchConsumer  # noqa: E402

router = ProtocolTypeRouter({"http": django_app, "websocket": URLRouter([path("ws", MatchConsumer.as_asgi())])})


async def application(scope, receive, send):
    if scope["type"] != "lifespan":
        return await router(scope, receive, send)
    while True:
        message = await receive()
        if message["type"] == "lifespan.startup":
            try:
                await runtime.start()
            except Exception as error:
                await send({"type": "lifespan.startup.failed", "message": str(error)})
                raise
            await send({"type": "lifespan.startup.complete"})
        elif message["type"] == "lifespan.shutdown":
            await runtime.stop()
            await send({"type": "lifespan.shutdown.complete"})
            return
