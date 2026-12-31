"""Pull the JSON object out of a model answer: drops <think> blocks and ``` fences, takes the outermost {...}."""
from __future__ import annotations

import json
import re


class JsonError(ValueError):
    pass


def parse_json(text: str | None) -> dict:
    if not text:
        raise JsonError("empty answer")
    t = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    t = re.sub(r"```(?:json)?", "", t)
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end <= start:
        raise JsonError("no JSON object in the answer")
    try:
        out = json.loads(t[start:end + 1])
    except json.JSONDecodeError as e:
        raise JsonError(f"bad JSON: {e.msg} at {e.pos}") from e
    if not isinstance(out, dict):
        raise JsonError("answer is not a JSON object")
    return out
