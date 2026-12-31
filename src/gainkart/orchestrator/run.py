"""The orchestrator: runs the steps in config/gainkart.yaml in order and moves results between agents.

`stream(ctx)` yields an Event per step (running -> done / failed / skipped), then one `finished` event with the
summary the phone shows. Each run is saved to data/runs/<run_id>.json (no screenshots, only what was read)."""
from __future__ import annotations

import json
import time
import uuid
from collections.abc import Iterator
from dataclasses import asdict, is_dataclass
from datetime import date

from gainkart.agents.basket import BasketAgent
from gainkart.agents.cart_reader import CartReaderAgent
from gainkart.agents.matcher import MatcherAgent
from gainkart.agents.offers import OffersAgent
from gainkart.agents.optimiser import OptimiserAgent
from gainkart.agents.verdict import VerdictAgent
from gainkart.core.config import Profile, Settings
from gainkart.core.contracts import Basket, Event, RunContext, StepResult

TITLES = {
    "basket": "Read diet plan",
    "read_carts": "Read cart screenshots",
    "match": "Match same products",
    "offers": "Apply cards and fees",
    "optimise": "Compare single vs split cart",
    "verdict": "Pehelwan's verdict",
}


class Orchestrator:
    def __init__(self, settings: Settings, profile: Profile, backend, on: date | None = None):
        self.s, self.p, self.on = settings, profile, on
        args = (settings, profile, backend)
        self.basket, self.reader, self.matcher = BasketAgent(*args), CartReaderAgent(*args), MatcherAgent(*args)
        self.offers, self.optimiser, self.verdict = OffersAgent(*args), OptimiserAgent(*args), VerdictAgent(*args)

    @staticmethod
    def new_context(**kw) -> RunContext:
        return RunContext(run_id=time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4], **kw)

    def make_basket(self, ctx: RunContext) -> StepResult:
        return self.basket.run(ctx)

    def stream(self, ctx: RunContext) -> Iterator[Event]:
        state: dict = {}
        events: list[dict] = []
        t0 = time.perf_counter()

        def emit(ev: Event):
            events.append(ev.to_dict())
            return ev

        for step in [s["name"] for s in self.s.steps]:
            if not self.s.step_enabled(step):
                yield emit(Event(step, "skipped", [self.p.reasons("verdict.skipped")]))
                continue
            yield emit(Event(step, "running"))
            try:
                res = self._run_step(step, ctx, state)
            except Exception as e:  # noqa: BLE001 - one broken step must not kill the feed
                res = StepResult(step=step, ok=False, error=f"{type(e).__name__}: {e}")
            if res.ok:
                state[step] = res.output
            out = _public(step, res.output) if res.ok else None
            why = res.why + ([f"Note: {res.error}"] if res.error and res.ok else [])
            yield emit(Event(step, "done" if res.ok else "failed", why if res.ok else why + [res.error or ""],
                             out, res.ms))
            if not res.ok:
                break
        summary = self._summary(ctx, state, round((time.perf_counter() - t0) * 1000))
        yield emit(Event("run", "finished", output=summary, ms=summary["ms"]))
        self._save(ctx, events)

    def run(self, ctx: RunContext) -> dict:
        last = None
        for ev in self.stream(ctx):
            last = ev
        return last.output if last else {}

    # ------------------------------------------------------------------ steps
    def _run_step(self, step: str, ctx: RunContext, st: dict) -> StepResult:
        if step == "basket":
            return self.basket.run(ctx)
        if step == "read_carts":
            return self.reader.run(ctx)
        basket = st.get("basket") or ctx.basket or Basket.from_dict(self.p.sample_basket, "sample")
        if step == "match":
            return self.matcher.run(ctx, basket, st["read_carts"])
        if step == "offers":
            return self.offers.run(ctx, st["match"], st["read_carts"], on=self.on)
        if step == "optimise":
            return self.optimiser.run(ctx, st["match"], st["offers"], on=self.on)
        if step == "verdict":
            return self.verdict.run(ctx, st["optimise"])
        raise ValueError(f"unknown step {step!r} in config/gainkart.yaml")

    def _summary(self, ctx: RunContext, st: dict, ms: int) -> dict:
        plan = st.get("optimise")
        basket = st.get("basket") or ctx.basket
        out = {"run_id": ctx.run_id, "ms": ms, "agent": self.s.agent_name,
               "basket": _plain(basket) if basket else None, "verdict": st.get("verdict"),
               "apps": [], "winner": None, "split": None}
        if plan:
            out["winner"] = plan.winner
            out["saved_vs_worst"], out["worst"] = plan.saved_vs_worst, plan.worst
            for app in plan.ranking:
                b = plan.bills[app]
                out["apps"].append({"app": app, "label": self.p.label(app),
                                    "color": self.p.stores.get(app, {}).get("color"), **_plain(b)})
            if plan.split:
                out["split"] = {"bills": [_plain(b) for b in plan.split], "total": plan.split_total,
                                "saving": plan.split_saving, "recommended": plan.split_recommended}
            out["why"] = plan.why
            if basket and plan.winner and basket.protein_g_day:
                week_protein = sum(i.protein_g_week or 0 for i in basket.items)
                if week_protein:
                    out["rupees_per_10g_protein"] = round(plan.bills[plan.winner].total / week_protein * 10, 1)
        return out

    def _save(self, ctx: RunContext, events: list[dict]) -> None:
        d = self.s.data_dir / "runs"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{ctx.run_id}.json").write_text(json.dumps(events, indent=1, ensure_ascii=False, default=str))


def _plain(x):
    if is_dataclass(x):
        return asdict(x)
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_plain(v) for v in x]
    return x


def _public(step: str, out):
    """What the feed shows per step (small)."""
    if step == "basket":
        return _plain(out)
    if step == "read_carts":
        return {a: {"lines": len(c.lines), "item_total": c.item_total, "files": c.files} for a, c in out.items()}
    if step == "match":
        return {"missing": out.missing, "detail": out.detail}
    if step == "offers":
        return {a: {"total": b.total, "card": b.card} for a, b in out.items()}
    if step == "optimise":
        return {"winner": out.winner, "split_total": out.split_total, "split_recommended": out.split_recommended}
    return _plain(out)
