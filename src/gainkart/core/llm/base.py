"""The model port: send a system prompt and messages, get the raw answer back. Agents never see a URL."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class LlmReply:
    ok: bool
    content: str | None = None
    host: str | None = None
    latency_ms: int | None = None
    error: str | None = None


class LlmBackend(Protocol):
    name: str

    def complete(self, task: str, system: str, messages: list[dict]) -> LlmReply: ...


def image_part(jpeg: bytes) -> dict:
    import base64
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()}}
