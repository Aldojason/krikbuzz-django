import logging
import re

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError, transaction
from rest_framework import exceptions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import push, runtime, services
from .ask import ask as ask_engine
from .auth import IsAdmin, IsFan, sign_token
from .models import Ball, ChatMessage, Match, Prediction, PushSubscription, Summary, User
from .moderation import local_check, moderate
from .scoring import BUCKETS, summary_line

log = logging.getLogger("match.api")


def fail(status, error, code=None, headers=None):
    return Response({"error": error, **({"code": code} if code else {})}, status=status, headers=headers)


def exception_handler(error, context):
    if isinstance(error, exceptions.NotAuthenticated):
        return fail(401, "Log in to continue", headers={"WWW-Authenticate": "Bearer"})
    if isinstance(error, exceptions.APIException):
        return fail(error.status_code, "Not allowed" if error.status_code == 403 else "Bad request")
    log.exception("request failed", exc_info=error)
    return fail(500, "Something went wrong")


def body(request):
    return request.data if isinstance(request.data, dict) else {}


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def client_ip(request):
    # Only the last X-Forwarded-For entry is written by our proxy; earlier ones can be faked.
    forwarded = request.headers.get("X-Forwarded-For") if settings.TRUST_PROXY else None
    return forwarded.split(",")[-1].strip() if forwarded else request.META.get("REMOTE_ADDR", "")


def with_match(view):
    def wrapper(request, match_id):
        match = Match.objects.filter(id=match_id).first()
        return view(request, match) if match else fail(404, "No such match")

    return wrapper


def session(user, status=200):
    return Response({"token": sign_token(user), "user": user.public()}, status=status)


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})


@api_view(["POST"])
def signup(request):
    data = body(request)
    email, password, name = data.get("email"), data.get("password"), data.get("name")
    if "\x00" in f"{email}{name}":
        return fail(400, "Remove unusual characters and try again")
    if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return fail(400, "Enter a valid email address")
    if not isinstance(password, str) or not 6 <= len(password) <= 128:
        return fail(400, "Password must be 6 to 128 characters")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40:
        return fail(400, "Name must be 1 to 40 characters")
    if local_check(name):
        return fail(422, "Choose a different name")
    # Password hashing is deliberately slow, so cap how fast one address can ask for it.
    if not runtime.get().limiter.allow(f"signup:{client_ip(request)}", 120, 60_000):
        return fail(429, "Too many sign-ups from this address, wait a minute")
    try:
        # The role is never read from the request.
        user = User.objects.create(email=email.lower(), name=name.strip(), password=make_password(password))
    except IntegrityError:
        return fail(409, "That email is already registered")
    return session(user, 201)


@api_view(["POST"])
def login(request):
    data = body(request)
    email, password = data.get("email"), data.get("password")
    if not isinstance(email, str) or not isinstance(password, str) or len(password) > 128:
        return fail(400, "Email and password are required")
    if not runtime.get().limiter.allow(f"login:{client_ip(request)}:{email.lower()}", 10, 60_000):
        return fail(429, "Too many attempts, wait a minute")
    user = User.objects.filter(email=email.lower()).first()
    if not user or not check_password(password, user.password):
        return fail(401, "Wrong email or password")
    return session(user)


@api_view(["GET"])
@permission_classes([IsFan])
def me(request):
    return Response({"user": request.user.public()})


@api_view(["GET"])
def matches(request):
    rows = Match.objects.order_by("-auto", "id")
    return Response({"matches": [{"id": m.id, "title": m.title, "status": "live", "lastSeq": m.last_seq, "game": m.state["game"],
                                  "battingTeam": m.state["innings"]["battingTeam"], "score": summary_line(m.state["innings"])} for m in rows]})


@api_view(["GET"])
@with_match
def snapshot(request, match):
    state = match.state
    # Bounded by last_seq so the feed matches this scorecard; later balls arrive over the socket.
    recent = Ball.objects.filter(match=match, game=state["game"], seq__lte=match.last_seq).order_by("-seq")[:36]
    summaries = Summary.objects.filter(match_id_ref=match.id).order_by("-game", "-innings")[:2]
    return Response({"id": match.id, "title": match.title, "lastSeq": match.last_seq, "game": state["game"], "result": state["result"],
                     "innings": [i for i in (state["previous"], state["innings"]) if i], "balls": [b.message() for b in recent],
                     "summaries": [s.data for s in summaries], "prediction": services.prediction_window(match)})


@api_view(["GET"])
@with_match
def balls(request, match):
    since = request.query_params.get("since", "0")
    if not re.fullmatch(r"[0-9]{1,15}", since):
        return fail(400, "since must be a non-negative integer")
    return Response({"balls": services.balls_since(match.id, int(since))})


@api_view(["POST"])
@permission_classes([IsFan])
@with_match
def predict(request, match):
    data = body(request)
    innings, over, bucket = data.get("innings"), data.get("over"), data.get("bucket")
    if not is_int(innings) or not is_int(over) or bucket not in BUCKETS:
        return fail(400, "Send innings (1-2), over (from 1) and bucket 0-5, 6-10 or 11+")
    with transaction.atomic():
        locked = services.lock_match_shared(match.id)  # the ball writer cannot start this over meanwhile
        if not services.is_open(locked, innings, over):
            return fail(409, "That over is locked or does not exist", "locked")
        game = services.prediction_window(locked)["game"]
        row, created = Prediction.objects.get_or_create(match_id=match.id, user=request.user, game=game, innings=innings,
                                                        over_no=over, defaults={"bucket": bucket})
    if not created:
        return fail(409, "You already predicted this over", "duplicate")
    runtime.get().boards.pop(match.id, None)
    return Response({"prediction": {"id": row.id, "game": game, "innings": innings, "over": over, "bucket": bucket}}, status=201)


@api_view(["GET"])
@permission_classes([IsFan])
@with_match
def my_predictions(request, match):
    rows = Prediction.objects.filter(match=match, user=request.user).order_by("-id")[:20]
    return Response({"window": services.prediction_window(match), "predictions": [
        {"game": p.game, "innings": p.innings, "over": p.over_no, "bucket": p.bucket, "points": p.points, "actualRuns": p.actual_runs}
        for p in rows]})


@api_view(["GET"])
@with_match
def leaderboard(request, match):
    if request.query_params.get("scope") == "game":
        return Response({"leaderboard": services.leaderboard(match.id, game=match.state["game"])})
    return Response({"leaderboard": runtime.get().board(match.id)})


@api_view(["GET"])
@permission_classes([IsFan])
@with_match
def my_stats(request, match):
    return Response(services.user_stats(match.id, request.user.id))


@api_view(["GET", "POST"])
@with_match
def chat(request, match):
    if request.method == "GET":
        rows = ChatMessage.objects.filter(match=match).select_related("user").order_by("-id")[:50]
        return Response({"messages": [chat_message(m) for m in reversed(list(rows))]})
    if request.user is None:
        raise exceptions.NotAuthenticated()
    text = body(request).get("text")
    text = text.strip() if isinstance(text, str) else ""
    if not text or len(text) > 280 or "\x00" in text:
        return fail(400, "Messages must be 1 to 280 characters")
    app = runtime.get()
    if not app.limiter.allow(f"chat:{match.id}:{request.user.id}", 5, 10_000):
        return fail(429, "Slow down: 5 messages per 10 seconds", "rate_limited", {"Retry-After": "10"})
    allowed, reason = moderate(app.llm, text)
    if not allowed:
        return fail(422, f"Message blocked: {reason}", "moderated")
    message = chat_message(ChatMessage.objects.create(match=match, user=request.user, text=text))
    app.publish(match.id, {"type": "chat", "matchId": match.id, **message})
    return Response({"message": message}, status=201)


def chat_message(m):
    return {"id": m.id, "userId": m.user_id, "name": m.user.name, "text": m.text, "createdAt": m.created_at.isoformat()}


@api_view(["POST"])
@permission_classes([IsFan])
@with_match
def ask(request, match):
    question = body(request).get("question")
    question = question.strip() if isinstance(question, str) else ""
    if not question or len(question) > 300:
        return fail(400, "Ask a question of up to 300 characters")
    app = runtime.get()
    if not app.limiter.allow(f"ask:{request.user.id}", 20, 60_000):
        return fail(429, "Too many questions, wait a moment")
    data = list(Ball.objects.filter(match=match, game=match.state["game"]).order_by("seq").values_list("data", flat=True))
    return Response(ask_engine(app.llm, question, data))


@api_view(["POST"])
@permission_classes([IsAdmin])
@with_match
def simulate(request, match):
    count = body(request).get("balls", 1)
    if not is_int(count) or not 1 <= count <= 36:
        return fail(400, "balls must be 1 to 36")
    return Response({"balls": [runtime.get().play(match.id) for _ in range(count)]})


@api_view(["GET"])
def push_key(request):
    return Response({"publicKey": push.keys()["publicKey"]})


@api_view(["POST"])
@permission_classes([IsFan])
@with_match
def push_subscribe(request, match):
    sub = body(request).get("subscription")
    if not push.valid_subscription(sub):
        return fail(400, "Unsupported push subscription")
    PushSubscription.objects.update_or_create(endpoint=sub["endpoint"], defaults={"user": request.user, "match_id_ref": match.id, "data": sub})
    return Response({"ok": True}, status=201)
