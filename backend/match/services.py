"""The single write path for deliveries, and the prediction and leaderboard rules."""
import random
import time

from django.db import connection, transaction
from django.db.models import Count, Q, Sum

from .models import Ball, Match, Prediction
from .scoring import apply_ball, prediction_points, summary_line
from .simulator import advance, game_complete, new_game, next_ball
from .teams import TEAMS

MATCHES = [("demo", "India vs Australia (simulated)", True),
           ("nets", "Practice match (admin driven)", False)]


def seed_matches(overs):
    known = {t["name"] for t in TEAMS}
    for match_id, title, auto in MATCHES:
        match, _ = Match.objects.get_or_create(id=match_id, defaults={"title": title, "auto": auto, "state": new_game(1, overs)})
        match.title = title
        if match.state["innings"]["battingTeam"] not in known:  # saved by an older version with other teams
            match.state, match.cur_innings, match.cur_over = new_game(match.state["game"] + 1, overs), 1, 0
        match.save(update_fields=["title", "state", "cur_innings", "cur_over"])


def balls_since(match_id, since, limit=None):
    rows = Ball.objects.filter(match_id=match_id, seq__gt=since).order_by("seq")
    return [b.message() for b in (rows[:limit] if limit else rows)]


def bowl_one(match_id, overs, rng=random):
    """One transaction per ball, locked on the match row: sequence, scorecard and prediction scoring together."""
    with transaction.atomic():
        match = Match.objects.select_for_update().filter(id=match_id).first()
        if not match:
            return None
        state = advance(match.state, overs)
        ball = next_ball(state, rng)
        innings = apply_ball(state["innings"], ball)
        state["freeHit"] = ball["extraType"] == "noball" or (ball["extraType"] == "wide" and state["freeHit"])
        if innings["innings"] == 2 and innings["complete"]:
            first = state["previous"]
            if innings["runs"] >= innings["target"]:
                state["result"] = f"{innings['battingTeam']} won by {10 - innings['wickets']} wickets"
            elif innings["runs"] == first["runs"]:
                state["result"] = "Match tied"
            else:
                state["result"] = f"{first['battingTeam']} won by {first['runs'] - innings['runs']} runs"
        seq = match.last_seq + 1
        over_complete = ball["legal"] and innings["legalBalls"] % 6 == 0
        ball.update(matchId=match_id, ts=int(time.time() * 1000), score=summary_line(innings),
                    overComplete=over_complete, inningsComplete=innings["complete"], result=state["result"])
        Ball.objects.create(match=match, seq=seq, game=state["game"], data=ball)
        match.last_seq, match.cur_innings, match.cur_over, match.state = seq, ball["innings"], ball["over"], state
        match.save(update_fields=["last_seq", "cur_innings", "cur_over", "state"])

        scored = 0
        here = Prediction.objects.filter(match_id=match_id, game=state["game"], innings=ball["innings"], points__isnull=True)
        if over_complete or innings["complete"]:
            runs = innings["overRuns"][ball["over"] - 1]
            for bucket in ("0-5", "6-10", "11+"):  # one UPDATE per bucket, however many fans predicted
                scored += here.filter(over_no=ball["over"], bucket=bucket).update(points=prediction_points(bucket, runs), actual_runs=runs)
        if innings["complete"]:
            here.update(points=0)  # overs that will never be bowled
    message = {**ball, "type": "ball", "seq": seq, "commentary": None, "commentarySource": None}
    return {"message": message, "innings": innings, "state": state, "scored": scored > 0}


def prediction_window(match):
    """What can still be predicted. A finished game means predictions are for the next one."""
    state = match.state
    innings = state["innings"]
    if game_complete(state):
        return {"game": state["game"] + 1, "innings": 1, "over": 1, "open": True}
    if innings["complete"]:
        return {"game": state["game"], "innings": 2, "over": 1, "open": True}
    next_over = match.cur_over + 1 if match.cur_innings == innings["innings"] else 1
    return {"game": state["game"], "innings": innings["innings"], "over": next_over, "open": next_over <= innings["overs"]}


def is_open(match, innings, over):
    window = prediction_window(match)
    if innings not in (1, 2) or over < 1 or over > match.state["innings"]["overs"]:
        return False
    return innings > window["innings"] or (innings == window["innings"] and over >= window["over"])


def lock_match_shared(match_id):
    """Fans predicting at once must not queue behind each other, only behind the ball writer."""
    if connection.vendor != "postgresql":
        return Match.objects.get(id=match_id)  # SQLite transactions are already serialised
    return list(Match.objects.raw("SELECT * FROM match_match WHERE id = %s FOR SHARE", [match_id]))[0]


def _ranking(match_id, game=None):
    picks = Prediction.objects.filter(match_id=match_id)
    if game is not None:
        picks = picks.filter(game=game)
    return (picks.values("user_id", "user__name")
            .annotate(total=Sum("points", default=0), exact=Count("id", filter=Q(points=10)), predictions=Count("id"))
            .order_by("-total", "-exact", "user_id"))


def user_stats(match_id, user_id):
    mine = _ranking(match_id).filter(user_id=user_id).first()
    if not mine:
        return {"points": 0, "rank": None, "predictions": 0}
    ahead = _ranking(match_id).filter(Q(total__gt=mine["total"]) | Q(total=mine["total"], exact__gt=mine["exact"])
                                      | Q(total=mine["total"], exact=mine["exact"], user_id__lt=user_id)).count()
    return {"points": mine["total"], "rank": ahead + 1, "predictions": mine["predictions"]}


def leaderboard(match_id, limit=50, game=None):
    rows = _ranking(match_id, game)[:limit]
    return [{"rank": i + 1, "userId": r["user_id"], "name": r["user__name"], "points": r["total"],
             "exact": r["exact"], "predictions": r["predictions"]} for i, r in enumerate(rows)]
