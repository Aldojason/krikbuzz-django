"""End-of-innings summary. Highlights are computed here; the model only writes the prose."""
import json
import re

from .scoring import overs_text


def highlights(s):
    name, bat = sorted(s["batters"].items(), key=lambda kv: (-kv[1]["runs"], kv[1]["balls"]))[0]
    bowler, bowl = sorted(s["bowlers"].items(), key=lambda kv: (-kv[1]["wickets"], kv[1]["runs"]))[0]
    big = s["overRuns"].index(max(s["overRuns"]))
    return [f"{name} top-scored with {bat['runs']} from {bat['balls']} balls.",
            f"{bowler} took {bowl['wickets']} for {bowl['runs']} in {overs_text(bowl['balls'])} overs.",
            f"Over {big + 1} was the biggest, bringing {s['overRuns'][big]} runs."]


def numbers_supported(text, source):
    allowed = set(re.findall(r"\d+(?:\.\d+)?", source))
    return all(n in allowed for n in re.findall(r"\d+(?:\.\d+)?", text))


def build_summary(llm, game, innings, result):
    data = {"game": game, "innings": innings["innings"], "team": innings["battingTeam"],
            "text": f"{innings['battingTeam']} finished on {innings['runs']}/{innings['wickets']} from {overs_text(innings['legalBalls'])} overs.",
            "highlights": highlights(innings), "result": result, "source": "template"}
    source = json.dumps(data)
    reply = llm.json('Write a two sentence cricket innings summary using only the facts given. Use digits for numbers and add '
                     'none of your own. Output {"text":string}.', source, timeout=8)
    text = reply.get("text") if isinstance(reply, dict) else None
    if isinstance(text, str) and len(text) < 500 and numbers_supported(text, source):
        data.update(text=text, source="ai")
    return data
