"""The orchestrator: runs the steps in config/gainkart.yaml in order and moves results between agents.

`stream(ctx)` yields an Event per step (running -> done / failed / skipped), then one `finished` event with the
summary the phone shows. Each run is saved to data/runs/<run_id>.json (no screenshots, only what was read)."""
from __future__ import annotations

import json
import queue
import threading
import time
import uuid
from collections.abc import Iterator
from dataclasses import asdict, is_dataclass
from datetime import date

from gainkart.agents.basket import BasketAgent
from gainkart.agents.cart_reader import CartReaderAgent
from gainkart.agents.list_parser import ListParserAgent
from gainkart.agents.live_prices import LivePricesAgent, to_table
from gainkart.agents.live_prices.agent import STOPPED
from gainkart.agents.matcher import MatcherAgent
from gainkart.agents.offers import OffersAgent
from gainkart.agents.optimiser import OptimiserAgent
from gainkart.agents.verdict import VerdictAgent
from gainkart.core.config import Profile, Settings
from gainkart.core.contracts import Basket, Event, RunContext, StepResult

TITLES = {
    "parse_list": "Read your list",
    "live_prices": "Check live prices",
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
        backend = backend if settings.ai else None
        args = (settings, profile, backend)
        self.basket, self.reader, self.matcher = BasketAgent(*args), CartReaderAgent(*args), MatcherAgent(*args)
        self.parser, self.live = ListParserAgent(*args), LivePricesAgent(settings, profile)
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
                if step == "live_prices":
                    res = yield from self._live_prices(ctx, state["parse_list"])
                else:
                    res = self._run_step(step, ctx, state)
            except Exception as e:  # noqa: BLE001 - one broken step must not kill the feed
                res = StepResult(step=step, ok=False, error=f"{type(e).__name__}: {e}")
            if res.ok:
                state[step] = res.output
                if step == "parse_list":
                    state["basket"] = res.output
                elif step == "live_prices":
                    state["match"], state["read_carts"] = res.output["table"], {}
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
    def _live_prices(self, ctx: RunContext, basket: Basket) -> Iterator[Event]:
        """Slow step (about 8 s an item): runs in a thread so each search shows on the phone as it happens."""
        res, why = StepResult(step="live_prices", ok=True), self.p.reasons
        t0, feed, box = time.perf_counter(), queue.Queue(), {}
        apps = [a for a in ctx.apps if a in self.s.live.get("apps", [])]
        if not apps:
            return StepResult(step="live_prices", ok=False, error=why("live.no_apps"))

        def work():
            try:
                box["out"] = self.live.run(basket, apps, on_event=lambda *e: feed.put(e))
            except Exception as e:  # noqa: BLE001 - reported as a failed step
                box["error"] = str(e)
            finally:
                feed.put(None)

        threading.Thread(target=work, daemon=True).start()
        done = 0
        while (e := feed.get()) is not None:
            app, item, status = e
            done += status != "searching"
            yield Event("live_prices", "progress", [f"{self.p.label(app)}: {item}"],
                        {"done": done, "of": len(apps) * len(basket.items), "app": app, "item_status": status})
        res.ms = round((time.perf_counter() - t0) * 1000)
        if "error" in box:
            res.ok, res.error = False, box["error"]
            return res
        out, names = box["out"], {i.key: i.name for i in basket.items}
        table = to_table(out, apps)
        for app in apps:
            cells = {k: row["apps"][app] for k, row in out["items"].items()}
            stop = next((c for c in cells.values() if c["status"] in STOPPED), None)
            lost = [k for k, c in cells.items() if c["status"] != "ok"]
            if stop:
                res.why.append(why("live.left_out", app=self.p.label(app), note=stop["note"] or stop["status"]))
                continue
            res.why.append(why("live.found", app=self.p.label(app), n=len(cells) - len(lost), of=len(cells)))
            if lost:
                res.why.append(why("live.not_found", app=self.p.label(app), items=", ".join(names[k] for k in lost)))
        if table.unavailable:
            res.why.append(why("match.nowhere", items=", ".join(names[k] for k in table.unavailable)))
        if assumed := [f"{names[k]} {row['assumed']}" for k, row in out["items"].items() if row["assumed"]]:
            res.why.append(why("live.assumed", items=", ".join(assumed)))
        check = [k for k, row in out["items"].items()
                 if any(row["apps"][a]["options"][0]["check"] for a in table.prices if k in table.prices[a])]
        if check:
            res.why.append(why("live.check", items=", ".join(names[k] for k in check)))
        if not table.prices:
            res.ok, res.error = False, why("live.nothing")
        res.output = {"table": table, "live": out}
        return res

    def _run_step(self, step: str, ctx: RunContext, st: dict) -> StepResult:
        if step == "parse_list":
            return self.parser.run(ctx)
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
               "apps": [], "winner": None, "split": None, "workflow": self.s.workflow}
        table = st.get("match")
        if table and basket:
            names = {i.key: i.name for i in basket.items}
            out["unavailable"] = [names[k] for k in table.unavailable]
        if "live_prices" in st:
            out["picks"] = _picks(st["live_prices"]["live"], table)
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


def _picks(live: dict, table) -> list[dict]:
    """What was picked per item and app, so you can check the products before you order."""
    rows = []
    for key, row in live["items"].items():
        apps = {}
        for app, c in row["apps"].items():
            o = c["options"][0] if c["options"] else None
            used = key in table.prices.get(app, {})
            apps[app] = {"status": c["status"], "used": used, **({k: o[k] for k in (
                "name", "pack", "packs", "price", "cost", "check")} if o and used else {})}
        rows.append({"key": key, "name": row["item"]["name"], "qty": row["item"]["qty"],
                     "assumed": row["assumed"], "apps": apps})
    return rows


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
    if step in ("basket", "parse_list"):
        return _plain(out)
    if step == "live_prices":
        return {"found": {a: len(p) for a, p in out["table"].prices.items()}, "location": out["live"]["location"]}
    if step == "read_carts":
        return {a: {"lines": len(c.lines), "item_total": c.item_total, "files": c.files} for a, c in out.items()}
    if step == "match":
        return {"missing": out.missing, "detail": out.detail}
    if step == "offers":
        return {a: {"total": b.total, "card": b.card} for a, b in out.items()}
    if step == "optimise":
        return {"winner": out.winner, "split_total": out.split_total, "split_recommended": out.split_recommended}
    return _plain(out)
