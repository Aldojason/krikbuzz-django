"""Pure cricket scoring. frontend/src/scoring.js is the browser twin; tests/test_parity.py keeps them identical."""
import math

BUCKETS = ["0-5", "6-10", "11+"]


def new_innings(innings, batting_team, bowling_team, overs, target=None):
    return {
        "innings": innings, "battingTeam": batting_team, "bowlingTeam": bowling_team, "target": target, "overs": overs,
        "runs": 0, "wickets": 0, "legalBalls": 0,
        "extras": {"wide": 0, "noball": 0, "bye": 0, "legbye": 0},
        "batters": {}, "order": [], "bowlers": {},
        "striker": None, "nonStriker": None, "bowler": None,
        "partnership": {"runs": 0, "balls": 0},
        "overRuns": [], "thisOver": [], "complete": False,
    }


def is_legal(ball):
    return ball.get("extraType") not in ("wide", "noball")


def total_runs(ball):
    return ball["runsBat"] + ball["extraRuns"]


def overs_text(legal):
    return f"{legal // 6}.{legal % 6}"


def run_rate(runs, legal):
    return math.floor(runs * 600 / legal + 0.5) / 100 if legal else 0


def bucket_of(runs):
    return "0-5" if runs <= 5 else "6-10" if runs <= 10 else "11+"


def prediction_points(bucket, runs):
    distance = abs(BUCKETS.index(bucket) - BUCKETS.index(bucket_of(runs)))
    return 10 if distance == 0 else 3 if distance == 1 else 0


def ball_symbol(ball):
    extra = ball.get("extraType")
    if ball.get("wicket"):
        return "W"
    if extra == "wide":
        return f"{ball['extraRuns']}wd"
    if extra == "noball":
        return f"{total_runs(ball)}nb"
    if extra == "bye":
        return f"{ball['extraRuns']}b"
    if extra == "legbye":
        return f"{ball['extraRuns']}lb"
    return str(ball["runsBat"])


def _batter(state, name):
    if name not in state["batters"]:
        state["batters"][name] = {"runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": None}
        state["order"].append(name)
    return state["batters"][name]


def apply_ball(state, ball):
    legal = is_legal(ball)
    total = total_runs(ball)
    extra = ball.get("extraType")
    over = ball["over"]
    if over != len(state["overRuns"]):
        while len(state["overRuns"]) < over:
            state["overRuns"].append(0)
        state["thisOver"] = []

    bat = _batter(state, ball["striker"])
    _batter(state, ball["nonStriker"])
    bat["runs"] += ball["runsBat"]
    if extra != "wide":
        bat["balls"] += 1
    if ball["runsBat"] == 4:
        bat["fours"] += 1
    if ball["runsBat"] == 6:
        bat["sixes"] += 1

    bowl = state["bowlers"].setdefault(ball["bowler"], {"balls": 0, "runs": 0, "wickets": 0})
    if legal:
        bowl["balls"] += 1
    # Byes and leg byes are not charged to the bowler.
    bowl["runs"] += ball["runsBat"] if extra in ("bye", "legbye") else total

    state["runs"] += total
    if extra:
        state["extras"][extra] += ball["extraRuns"]
    if legal:
        state["legalBalls"] += 1
    state["overRuns"][over - 1] += total
    state["thisOver"].append(ball_symbol(ball))
    state["partnership"]["runs"] += total
    if extra != "wide":
        state["partnership"]["balls"] += 1

    # Ends change on odd runs actually run.
    ran = ball["extraRuns"] - 1 if extra == "wide" else ball["extraRuns"] if extra in ("bye", "legbye") else ball["runsBat"]
    striker, non_striker = ball["striker"], ball["nonStriker"]
    if ran % 2 == 1:
        striker, non_striker = non_striker, striker

    wicket = ball.get("wicket")
    if wicket:
        state["wickets"] += 1
        state["batters"][wicket["batter"]]["out"] = {
            "type": wicket["type"],
            "bowler": None if wicket["type"] == "run out" else ball["bowler"],
            "fielder": wicket.get("fielder"),
        }
        if wicket["type"] != "run out":
            bowl["wickets"] += 1
        state["partnership"] = {"runs": 0, "balls": 0}
        new_batter = ball.get("newBatter")
        if new_batter:
            _batter(state, new_batter)
        if striker == wicket["batter"]:
            striker = new_batter
        elif non_striker == wicket["batter"]:
            non_striker = new_batter
    if legal and state["legalBalls"] % 6 == 0:
        striker, non_striker = non_striker, striker

    state["striker"], state["nonStriker"], state["bowler"] = striker, non_striker, ball["bowler"]
    state["complete"] = (state["wickets"] >= 10 or state["legalBalls"] >= state["overs"] * 6
                         or (state["target"] is not None and state["runs"] >= state["target"]))
    return state


def summary_line(state):
    return {"runs": state["runs"], "wickets": state["wickets"], "overs": overs_text(state["legalBalls"]),
            "runRate": run_rate(state["runs"], state["legalBalls"]), "target": state["target"]}
