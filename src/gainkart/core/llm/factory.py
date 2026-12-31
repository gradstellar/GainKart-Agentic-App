from __future__ import annotations

from gainkart.core.config.settings import Settings
from gainkart.core.llm.fake import FakeBackend
from gainkart.core.llm.glimmer import GlimmerBackend


def make_backend(s: Settings):
    if s.backend == "fake":
        return FakeBackend()
    return GlimmerBackend(s.llm_urls, s.llm_model, s.llm_timeout_s, s.llm_max_tokens, s.llm_api_key)
