"""One line per ball, written from that ball's data only and checked against it."""
import json
import re

from .scoring import total_runs
from .teams import ROSTER

SYSTEM = ("You are a lively cricket commentator. For each ball write ONE short line (under 20 words). Use ONLY the facts "
          "given for that ball: no statistics, history, crowd, weather or shot direction you were not told. "
          'Output {"lines":[{"id":number,"text":string}]}.')
WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
         "hundred": 100, "fifty": 50, "century": 100}


def facts(b):
    wicket = b.get("wicket")
    return {"over": b["label"], "bowler": b["bowler"], "batter": b["striker"], "runsOffBat": b["runsBat"],
            "extraType": b["extraType"], "extraRuns": b["extraRuns"], "totalRuns": total_runs(b),
            "wicket": {"type": wicket["type"], "batterOut": wicket["batter"], "fielder": wicket.get("fielder")} if wicket else None,
            "freeHit": b.get("freeHit", False), "scoreAfter": f"{b['score']['runs']}/{b['score']['wickets']}"}


def template_line(b):
    who = f"{b['bowler']} to {b['striker']}"
    seq = b.get("seq", 0)
    pick = lambda options: options[seq % len(options)]  # noqa: E731
    wicket, extra, runs = b.get("wicket"), b.get("extraType"), b["runsBat"]
    if wicket:
        fielder = wicket.get("fielder")
        how = {"bowled": "bowled him", "lbw": "trapped leg before", "caught": f"caught by {fielder}",
               "run out": f"run out by {fielder}", "stumped": f"stumped by {fielder}"}[wicket["type"]]
        return f"{who}, OUT! {wicket['batter']} is {how}."
    if extra == "wide":
        return f"{who}, wide. A free run for {b['battingTeam']}."
    if extra == "noball":
        return f"{who}, no-ball{f' and {runs} off the bat' if runs else ''}. Free hit coming."
    if extra:
        return f"{who}, they sneak a {'bye' if extra == 'bye' else 'leg bye'}."
    if runs == 6:
        return f"{who}, " + pick(["SIX! Cleared the ropes with room to spare.", "SIX! That has gone a long way.", "SIX! Clean as you like."])
    if runs == 4:
        return f"{who}, " + pick(["FOUR! Threaded through the gap.", "FOUR! Races away to the rope.", "FOUR! Timed beautifully."])
    if runs == 0:
        return f"{who}, " + pick(["no run, tidy delivery.", "dot ball, straight to the fielder.", "no run, beaten for pace."])
    return f"{who}, {runs} run{'s' if runs > 1 else ''}, " + pick(["worked into the gap.", "good running.", "pushed into the deep."])


def is_grounded(line, b, roster=ROSTER):
    """Reject a generated line that states a number or event the ball data does not contain."""
    if not isinstance(line, str) or not 8 <= len(line) <= 200 or "\n" in line:
        return False
    allowed = {int(n) for n in re.findall(r"\d+", json.dumps(facts(b)))}
    lower = line.lower()
    if any(int(n) not in allowed for n in re.findall(r"\d+", lower)):
        return False
    if any(re.search(rf"\b{word}s?\b", lower) and number not in allowed for word, number in WORDS.items()):
        return False
    if re.search(r"\b(sixes|maximum|six)\b", lower) and b["runsBat"] != 6:
        return False
    if re.search(r"\b(fours?|boundary)\b", lower) and b["runsBat"] not in (4, 6):
        return False
    if not b.get("wicket") and re.search(r"\b(out|wicket|bowled him|dismiss\w*|caught|gone)\b", lower):
        return False
    if re.search(r"\b(hat.?trick|fastest|record|career|first time|milestone|partnership|over rate)\b", lower):
        return False
    wicket = b.get("wicket") or {}
    present = " ".join(filter(None, [b["striker"], b["bowler"], wicket.get("batter"), wicket.get("fielder")])).lower()
    return not any(re.search(rf"\b{part}\b", lower) and part not in present for name in roster for part in name.lower().split())
