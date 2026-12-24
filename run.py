"""Start everything: python run.py  (reads .env, creates the database, serves http://localhost:3000)."""
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "krikbuzz.settings")

import django  # noqa: E402

django.setup()

import uvicorn  # noqa: E402
from django.conf import settings  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import connection  # noqa: E402


def migrate():
    if connection.vendor != "postgresql":
        return call_command("migrate", verbosity=0)
    with connection.cursor() as cursor:  # two instances booting together must not race
        cursor.execute("SELECT pg_advisory_lock(727274)")
        try:
            call_command("migrate", verbosity=0)
        finally:
            cursor.execute("SELECT pg_advisory_unlock(727274)")


if __name__ == "__main__":
    migrate()
    connection.close()
    port = int(os.environ.get("PORT", "3000"))
    ai = "on" if all(settings.LLM[k] for k in ("api_key", "base_url", "model")) else "off: template commentary and rule-based answers"
    print(f"Krikbuzz Live on http://localhost:{port} (LLM {ai})", flush=True)
    uvicorn.run("krikbuzz.asgi:application", host="0.0.0.0", port=port, log_level="warning",
                ws_per_message_deflate=False, ws_max_size=1024, proxy_headers=False)
