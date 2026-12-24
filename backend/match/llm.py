"""Minimal client for any OpenAI-compatible endpoint. Returns parsed JSON or None; callers always have a fallback."""
import json
import logging
import re
import time

import httpx

log = logging.getLogger("match.llm")


class Llm:
    def __init__(self, api_key="", base_url="", model="", **_):
        self.api_key, self.base_url, self.model = api_key, base_url, model
        self.enabled = bool(api_key and base_url and model)
        self.paused_until = 0

    def json(self, system, user, timeout=4.0, max_tokens=800):
        if not self.enabled or time.monotonic() < self.paused_until:
            return None
        body = {"model": self.model, "temperature": 0.4, "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": f"{system}\nReply with JSON only."}, {"role": "user", "content": user}]}
        if "gpt-oss" in self.model:
            body["reasoning_effort"] = "low"
        try:
            response = httpx.post(f"{self.base_url}/chat/completions", json=body, timeout=timeout,
                                  headers={"authorization": f"Bearer {self.api_key}"})
            if response.status_code != 200:
                if response.status_code == 429 or response.status_code >= 500:
                    self.paused_until = time.monotonic() + 30
                log.warning("llm http %s", response.status_code)
                return None
            found = re.search(r"\{.*\}", response.json()["choices"][0]["message"]["content"] or "", re.S)
            return json.loads(found.group()) if found else None
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
            log.warning("llm failed: %s", type(error).__name__)
            return None
