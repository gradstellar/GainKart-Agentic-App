"""MuseGlimmer over vLLM's OpenAI-style API. Hosts are tried in order; a host that fails is skipped for 60 s."""
from __future__ import annotations

import threading
import time

import httpx

from gainkart.core.llm.base import LlmReply


class GlimmerBackend:
    name = "glimmer"

    def __init__(self, urls: list[str], model: str, timeout_s: float = 180, max_tokens: int = 4096,
                 api_key: str | None = None):
        if not urls:
            raise ValueError("GAINKART_LLM_URLS is empty: set it in .env, or use GAINKART_BACKEND=fake")
        self.urls, self.model, self.max_tokens = urls, model, max_tokens
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.Client(timeout=httpx.Timeout(timeout_s, connect=8.0), headers=headers)
        self._cooldown: dict[str, float] = {}
        self._lock = threading.Lock()

    def _order(self) -> list[str]:
        now = time.monotonic()
        with self._lock:
            ready = [u for u in self.urls if self._cooldown.get(u, 0) <= now]
        return ready or list(self.urls)

    def complete(self, task: str, system: str, messages: list[dict]) -> LlmReply:
        body = {"model": self.model, "temperature": 0, "max_tokens": self.max_tokens,
                "messages": [{"role": "system", "content": system}, *messages]}
        last = LlmReply(ok=False, error="no host tried")
        for url in self._order():
            t0 = time.perf_counter()
            try:
                r = self._client.post(f"{url.rstrip('/')}/chat/completions", json=body)
            except httpx.HTTPError as e:
                with self._lock:
                    self._cooldown[url] = time.monotonic() + 60
                last = LlmReply(ok=False, host=url, error=f"{type(e).__name__}: {e}"[:300])
                continue
            ms = round((time.perf_counter() - t0) * 1000)
            if r.status_code != 200:
                last = LlmReply(ok=False, host=url, latency_ms=ms, error=f"HTTP {r.status_code}: {r.text[:200]}")
                if r.status_code == 400:      # our request is wrong; another host won't help
                    return last
                continue
            choice = (r.json().get("choices") or [{}])[0]
            if choice.get("finish_reason") == "length":
                return LlmReply(ok=False, host=url, latency_ms=ms,
                                error=f"answer cut off at max_tokens={self.max_tokens}")
            return LlmReply(ok=True, content=(choice.get("message") or {}).get("content"), host=url,
                            latency_ms=ms)
        return last

    def ping(self) -> list[tuple[str, str]]:
        out = []
        for url in self.urls:
            try:
                r = self._client.get(f"{url.rstrip('/')}/models", timeout=8)
                ids = [m.get("id") for m in r.json().get("data", [])] if r.status_code == 200 else []
                out.append((url, f"up · {', '.join(ids)}" if ids else f"HTTP {r.status_code}"))
            except (httpx.HTTPError, ValueError) as e:
                out.append((url, f"down · {type(e).__name__}"))
        return out
