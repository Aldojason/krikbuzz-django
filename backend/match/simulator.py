import random

from .scoring import is_legal, new_innings
from .teams import TEAMS, team_by_name

OUTCOMES = [("0", 31), ("1", 33), ("2", 8), ("3", 1), ("4", 11), ("6", 6),
            ("W", 5), ("wide", 3), ("noball", 1), ("legbye", 1), ("bye", 0.5)]


def _pick(rng, weighted):
    return rng.choices([v for v, _ in weighted], [w for _, w in weighted])[0]


def start_innings(innings, overs, target=None):
    return new_innings(innings, TEAMS[innings - 1]["name"], TEAMS[2 - innings]["name"], overs, target)


def new_game(game, overs):
    return {"game": game, "innings": start_innings(1, overs), "previous": None, "result": None, "freeHit": False}


def game_complete(state):
    return state["innings"]["innings"] == 2 and state["innings"]["complete"]


def advance(state, overs):
    """Move to whatever should be bowled next: same innings, the chase, or a fresh game."""
    if not state["innings"]["complete"]:
        return state
    if state["innings"]["innings"] == 1:
        first = state["innings"]
        return {**state, "previous": first, "innings": start_innings(2, overs, first["runs"] + 1), "freeHit": False}
    return new_game(state["game"] + 1, overs)


def next_ball(state, rng=random):
    s = state["innings"]
    batting, bowling = team_by_name(s["battingTeam"]), team_by_name(s["bowlingTeam"])
    over = s["legalBalls"] // 6 + 1
    attack = bowling["players"][6:]
    ball = {
        "game": state["game"], "innings": s["innings"], "over": over, "ball": s["legalBalls"] % 6 + 1,
        "battingTeam": s["battingTeam"], "bowlingTeam": s["bowlingTeam"], "target": s["target"], "oversLimit": s["overs"],
        "striker": s["striker"] or batting["players"][0], "nonStriker": s["nonStriker"] or batting["players"][1],
        "bowler": attack[(over - 1) % len(attack)],
        "runsBat": 0, "extraType": None, "extraRuns": 0, "wicket": None, "newBatter": None, "freeHit": state["freeHit"],
    }
    outcome = _pick(rng, OUTCOMES)
    if outcome == "W":
        kind = "run out" if state["freeHit"] else _pick(rng, [("caught", 55), ("bowled", 22), ("lbw", 12), ("run out", 8), ("stumped", 3)])
        fielders = [p for p in bowling["players"] if p != ball["bowler"]]
        ball["wicket"] = {"type": kind, "batter": ball["striker"],
                          "fielder": rng.choice(fielders) if kind in ("caught", "run out", "stumped") else None}
        used = {*s["order"], ball["striker"], ball["nonStriker"]}
        ball["newBatter"] = None if s["wickets"] + 1 >= 10 else next((p for p in batting["players"] if p not in used), None)
    elif outcome == "wide":
        ball.update(extraType="wide", extraRuns=1)
    elif outcome == "noball":
        ball.update(extraType="noball", extraRuns=1, runsBat=_pick(rng, [(0, 4), (1, 4), (4, 1), (6, 1)]))
    elif outcome in ("bye", "legbye"):
        ball.update(extraType=outcome, extraRuns=1)
    else:
        ball["runsBat"] = int(outcome)
    ball["label"] = f"{over - 1}.{ball['ball']}"
    ball["legal"] = is_legal(ball)
    return ball
