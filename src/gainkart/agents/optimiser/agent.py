"""Optimiser agent (step 5): one app, or a 2-app split? Code, no model.

    single: apps that have every item, ranked by final bill
    split: for each pair of apps, each item goes to the cheaper app, then items move one at a time while that
           lowers the two bills together (fees and offer minimums make this non-obvious)
    a split is recommended only when it saves at least profile.split_min_saving"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from itertools import combinations

from gainkart.agents.base import BaseAgent
from gainkart.agents.matcher import PriceTable
from gainkart.agents.offers.calculator import make_bill
from gainkart.core.contracts import Bill, RunContext, StepResult


@dataclass
class Plan:
    ranking: list[str]                      # apps, cheapest complete first, then incomplete
    winner: str | None
    bills: dict[str, Bill]
    split: list[Bill] | None = None
    split_total: float | None = None
    split_saving: float | None = None
    split_recommended: bool = False
    saved_vs_worst: float = 0.0
    worst: str | None = None
    why: list[str] = field(default_factory=list)


class OptimiserAgent(BaseAgent):
    name = "optimise"

    def run(self, ctx: RunContext, table: PriceTable, bills: dict[str, Bill], on: date | None = None) -> StepResult:
        res = StepResult(step=self.name, ok=True)
        with self.timed(res):
            label = self.p.label
            complete = sorted([a for a, b in bills.items() if not b.missing], key=lambda a: bills[a].total)
            partial = sorted([a for a, b in bills.items() if b.missing],
                             key=lambda a: (len(bills[a].missing), bills[a].total))
            for a in partial:
                res.why.append(self.why("optimise.incomplete", app=label(a), n=len(bills[a].missing)))
            plan = Plan(ranking=complete + partial, winner=complete[0] if complete else None, bills=bills)
            if plan.winner:
                plan.worst = complete[-1]
                plan.saved_vs_worst = round(bills[plan.worst].total - bills[plan.winner].total, 2)
                res.why.append(self.why("optimise.winner", app=label(plan.winner), total=bills[plan.winner].total,
                                        saved=plan.saved_vs_worst, worst=label(plan.worst)))
            else:
                res.ok, res.error = False, "no app has every item; add the missing items to at least one cart"

            needed = [k for k in {k for p in table.prices.values() for k in p}]
            best = self._best_split(table, needed, on)
            limit = float(self.p.me.get("split_min_saving", 75))
            if best and plan.winner:
                a_bill, b_bill = best
                total = round(a_bill.total + b_bill.total, 2)
                saving = round(bills[plan.winner].total - total, 2)
                plan.split, plan.split_total, plan.split_saving = [a_bill, b_bill], total, saving
                if saving <= 0:
                    res.why.append(self.why("optimise.split_none"))
                else:
                    plan.split_recommended = saving >= limit
                    key = "optimise.split_better" if plan.split_recommended else "optimise.split_skipped"
                    res.why.append(self.why(key, a=label(a_bill.app), b=label(b_bill.app), total=total,
                                            saving=saving, limit=limit))
            plan.why = list(res.why)
            res.output = plan
        return res

    def _best_split(self, table: PriceTable, needed: list[str], on):
        best, best_total = None, None
        for a, b in combinations(sorted(table.prices), 2):
            pa, pb = table.prices[a], table.prices[b]
            if any(k not in pa and k not in pb for k in needed):
                continue
            side = {k: (a if pb.get(k) is None or (pa.get(k) is not None and pa[k] <= pb[k]) else b) for k in needed}

            def cost(sd, a=a, b=b, pa=pa, pb=pb):
                ka = {k: pa[k] for k, s in sd.items() if s == a}
                kb = {k: pb[k] for k, s in sd.items() if s == b}
                if not ka or not kb:
                    return None, None
                ba, bb = make_bill(a, ka, self.p, on=on), make_bill(b, kb, self.p, on=on)
                return round(ba.total + bb.total, 2), (ba, bb)

            total, bills = cost(side)
            for _ in range(len(needed) * 2):           # move one item at a time while it helps
                improved = False
                for k in needed:
                    other = b if side[k] == a else a
                    if (pa if other == a else pb).get(k) is None:
                        continue
                    trial = {**side, k: other}
                    t, bl = cost(trial)
                    if t is not None and (total is None or t < total - 0.005):
                        side, total, bills, improved = trial, t, bl, True
                if not improved:
                    break
            if total is not None and (best_total is None or total < best_total):
                best, best_total = bills, total
        return best
