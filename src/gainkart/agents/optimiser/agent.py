"""Optimiser agent (step 5): one app, or a 2-app split? Code, no model.

    single: apps that have every item, ranked by final bill
    split: for each pair of apps, up to 12 shared items: every way to divide them is priced, so the answer is exact.
           Longer lists: several starting splits, then items move or swap while that lowers the two bills together
    no app has every item: the split that covers the list, else the app with the fewest missing items
    a split is recommended only when it saves at least profile.split_min_saving"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from itertools import combinations, product

from gainkart.agents.base import BaseAgent
from gainkart.agents.matcher import PriceTable
from gainkart.agents.offers.calculator import make_bill
from gainkart.core.contracts import Bill, RunContext, StepResult

EXACT_UP_TO = 12        # 2^12 divisions per pair of apps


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
            complete = sorted([a for a, b in bills.items() if table.prices[a] and not b.missing], key=lambda a: bills[a].total)
            partial = sorted([a for a, b in bills.items() if table.prices[a] and b.missing],
                             key=lambda a: (len(bills[a].missing), bills[a].total))
            for a in partial:
                res.why.append(self.why("optimise.incomplete", app=label(a), n=len(bills[a].missing)))
            plan = Plan(ranking=complete + partial, winner=complete[0] if complete else None, bills=bills)
            if plan.winner:
                plan.worst = complete[-1]
                plan.saved_vs_worst = round(bills[plan.worst].total - bills[plan.winner].total, 2)
                key = "optimise.winner" if plan.worst != plan.winner else "optimise.only_one"
                res.why.append(self.why(key, app=label(plan.winner), total=bills[plan.winner].total,
                                        saved=plan.saved_vs_worst, worst=label(plan.worst)))
            elif not partial:
                res.ok, res.error = False, self.why("optimise.nothing")
                return res

            needed = sorted({k for p in table.prices.values() for k in p})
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
            elif best:
                plan.split = list(best)
                plan.split_total = round(best[0].total + best[1].total, 2)
                plan.split_recommended = True
                res.why.append(self.why("optimise.split_only", a=label(best[0].app), b=label(best[1].app),
                                        total=plan.split_total))
            elif not plan.winner:
                a = partial[0]
                res.why.append(self.why("optimise.closest", app=label(a), have=len(table.prices[a]), n=len(needed)))
            plan.why = list(res.why)
            res.output = plan
        return res

    def _best_split(self, table: PriceTable, needed: list[str], on):
        frozen = replace(self.p, fixed_toggles=self.p.toggles())
        best, best_total = None, None
        for a, b in combinations(sorted(table.prices), 2):
            pa, pb = table.prices[a], table.prices[b]
            if any(k not in pa and k not in pb for k in needed):
                continue
            only_a = [k for k in needed if k not in pb]
            both = [k for k in needed if k in pa and k in pb]
            seen: dict[tuple[str, float], float] = {}

            def total_of(app, prices, seen=seen):
                key = (app, round(sum(prices.values()), 2))        # a bill depends only on the item total
                if key not in seen:
                    seen[key] = make_bill(app, prices, frozen, on=on).total
                return seen[key]

            def parts(on_a, pa=pa, pb=pb, only_a=only_a):
                keep = {*only_a, *on_a}
                return {k: pa[k] for k in needed if k in keep}, {k: pb[k] for k in needed if k not in keep}

            def cost(on_a, a=a, b=b, parts=parts, total_of=total_of):
                ka, kb = parts(on_a)
                return round(total_of(a, ka) + total_of(b, kb), 2) if ka and kb else float("inf")

            if len(both) <= EXACT_UP_TO:
                tries = ([k for k, y in zip(both, bits, strict=True) if y] for bits in product((0, 1), repeat=len(both)))
                on_a = min(tries, key=cost)
            else:
                starts = [{k for k in both if pa[k] <= pb[k]}, set(both), set()]
                starts += [set(both) - {k} for k in both] + [{k} for k in both]
                on_a = min((_improve(s, both, cost) for s in starts), key=cost)
            total = cost(on_a)
            if total < float("inf") and (best_total is None or total < best_total):
                ka, kb = parts(on_a)
                best, best_total = (make_bill(a, ka, frozen, on=on), make_bill(b, kb, frozen, on=on)), total
        return best


def _improve(start: set[str], both: list[str], cost) -> set[str]:
    """Move one item, or swap two, as long as the two bills together get cheaper."""
    now, now_cost = set(start), cost(start)
    while True:
        moves = [now ^ {k} for k in both] + [now ^ {x, y} for x in now for y in both if y not in now]
        nxt = min(moves, key=cost)
        if cost(nxt) >= now_cost - 0.005:
            return now
        now, now_cost = nxt, cost(nxt)
