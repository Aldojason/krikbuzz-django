import os
import secrets
import warnings
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlparse

from .env import load_env

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT = BASE_DIR.parent
load_env(ROOT / ".env")

# WhiteNoise hands Django small static files through a sync iterator; that is fine here.
warnings.filterwarnings("ignore", message="StreamingHttpResponse must consume synchronous iterators")

env = os.environ.get
PRODUCTION = env("APP_ENV") == "production"
if PRODUCTION and not (env("SECRET_KEY") and env("ADMIN_PASSWORD")):
    raise RuntimeError("SECRET_KEY and ADMIN_PASSWORD are required in production")

TRUST_PROXY = PRODUCTION or env("TRUST_PROXY") == "true"  # read the client address from X-Forwarded-For
SECRET_KEY = env("SECRET_KEY") or secrets.token_hex(32)
DEBUG = False
ALLOWED_HOSTS = ["*"]  # no cookies or host-based links, so the Host header is not trusted for anything
INSTALLED_APPS = ["rest_framework", "channels", "match"]
MIDDLEWARE = [
    "match.middleware.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "krikbuzz.urls"
ASGI_APPLICATION = "krikbuzz.asgi.application"
USE_TZ = True
APPEND_SLASH = False
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

database_url = env("DATABASE_URL")
if database_url:
    url = urlparse(database_url)
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": url.path.lstrip("/"), "USER": unquote(url.username or ""), "PASSWORD": unquote(url.password or ""),
        "HOST": url.hostname, "PORT": url.port or 5432,
        "OPTIONS": {**dict(parse_qsl(url.query)), "pool": {"min_size": 1, "max_size": int(env("PG_POOL", "10"))}},
    }}
else:
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": env("SQLITE_PATH") or BASE_DIR / "db.sqlite3",
        # One writer at a time, taken up front, so a ball and a prediction cannot interleave.
        "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE", "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;"},
    }}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["match.auth.BearerAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": [],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "match.views.exception_handler",
}

# The built React app. Served by the same process as the API.
FRONTEND_DIST = ROOT / "frontend" / "dist"
if FRONTEND_DIST.exists():
    WHITENOISE_ROOT = FRONTEND_DIST
    WHITENOISE_INDEX_FILE = True

# App settings
ADMIN_EMAIL = (env("ADMIN_EMAIL") or "admin@krikbuzz.local").lower()
ADMIN_PASSWORD = env("ADMIN_PASSWORD") or "admin12345"  # development only
REDIS_URL = env("REDIS_URL", "")
TICK_SECONDS = min(float(env("TICK_MS", "2000")), 2800) / 1000
DEMO_OVERS = int(env("DEMO_OVERS", "20"))
KEEP_GAMES = int(env("KEEP_GAMES", "100"))
AUTO_SIMULATE = env("AUTO_SIMULATE", "true") != "false"
VAPID_SUBJECT = env("VAPID_SUBJECT", "mailto:admin@krikbuzz.local")

_PROVIDERS = {
    "groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-20b"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-3.8-flash"),
    "openrouter": ("https://openrouter.ai/api/v1", ""),
}
_base, _model = _PROVIDERS.get(env("LLM_PROVIDER", "groq"), ("", ""))
LLM = {
    "api_key": env("LLM_API_KEY", ""),
    "base_url": (env("LLM_BASE_URL") or _base).rstrip("/"),
    "model": env("LLM_MODEL") or _model,
    "batch_seconds": int(env("LLM_BATCH_MS", "8000")) / 1000,
}

LOGGING = {
    "version": 1, "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {"match": {"level": "INFO"}, "django.request": {"level": "ERROR"}, "httpx": {"level": "WARNING"}},
}
