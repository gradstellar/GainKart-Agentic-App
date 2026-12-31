"""No model. Every call fails on purpose, so each agent takes its non-model fallback. Tests and offline demos.

Pass `answers={task: "raw text"}` to script a reply for a task instead."""
from __future__ import annotations

from gainkart.core.llm.base import LlmReply


class FakeBackend:
    name = "fake"

    def __init__(self, answers: dict[str, str] | None = None):
        self.answers = answers or {}
        self.calls: list[str] = []

    def complete(self, task: str, system: str, messages: list[dict]) -> LlmReply:
        self.calls.append(task)
        if task in self.answers:
            return LlmReply(ok=True, content=self.answers[task], host="fake", latency_ms=0)
        return LlmReply(ok=False, host="fake", error="model is off (fake backend)")
