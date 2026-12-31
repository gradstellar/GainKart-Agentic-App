"""What every agent gets: settings, your personal pack, the model backend. Agents don't call each other."""
from __future__ import annotations

import time
from contextlib import contextmanager

from gainkart.core.config import Profile, Settings
from gainkart.core.contracts import StepResult


class BaseAgent:
    name = "base"

    def __init__(self, settings: Settings, profile: Profile, backend):
        self.s, self.p, self.llm = settings, profile, backend
        self.why = profile.reasons

    @contextmanager
    def timed(self, res: StepResult):
        t0 = time.perf_counter()
        yield res
        res.ms = round((time.perf_counter() - t0) * 1000)
