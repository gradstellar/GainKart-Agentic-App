"""Matcher agent (step 3): which cart line is which basket item, and at what price for the plan's quantity.

    per app: model (prompt match_vN) gives {line -> key, qty_factor}   e.g. Paneer 200 g x1 -> factor 2
    model off or bad answer -> name matching (rapidfuzz), factor 1
    output: PriceTable = {app: {key: price for the plan quantity}} + what matched how"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from rapidfuzz import fuzz, process

from gainkart.agents.base import BaseAgent
from gainkart.core.contracts import Basket, CartRead, RunContext, StepResult
from gainkart.core.llm import JsonError, parse_json


@dataclass
class PriceTable:
    prices: dict[str, dict[str, float]] = field(default_factory=dict)      # app -> key -> ₹
    detail: dict[str, list[dict]] = field(default_factory=dict)            # app -> [{line, key, factor, by}]
    missing: dict[str, list[str]] = field(default_factory=dict)            # app -> keys not in the cart
    unavailable: list[str] = field(default_factory=list)                   # keys no app has

    def drop_unavailable(self) -> None:
        """An item no app has must not stop the comparison: leave it out for every app and report it."""
        if not any(self.prices.values()):
            return
        in_all = set.intersection(*(set(m) for m in self.missing.values()))
        self.unavailable = [k for k in next(iter(self.missing.values())) if k in in_all]
        self.missing = {a: [k for k in m if k not in in_all] for a, m in self.missing.items()}


class MatcherAgent(BaseAgent):
    name = "match"

    def run(self, ctx: RunContext, basket: Basket, carts: dict[str, CartRead]) -> StepResult:
        res = StepResult(step=self.name, ok=True)
        with self.timed(res):
            table = PriceTable()
            names = {i.key: i.name for i in basket.items}
            terms = {i.key: [i.name.lower(), *(a.lower() for a in i.aliases)] for i in basket.items}
            for app, cart in carts.items():
                pairs, by = self._by_model(basket, cart), "model"
                if pairs is None:
                    pairs, by = self._by_name(terms, cart), "name"
                else:
                    res.used_model = True
                prices: dict[str, float] = {}
                detail = []
                for idx, key, factor, note in pairs:
                    line = cart.lines[idx]
                    prices[key] = round(prices.get(key, 0) + line.price * factor, 2)
                    detail.append({"line": line.name, "count": line.count, "price": line.price, "key": key,
                                   "factor": factor, "by": by, "note": note})
                    if factor != 1:
                        res.why.append(self.why("match.qty_scaled", app=self.p.label(app), line=line.name,
                                                factor=_short(1 / factor if factor else 0)))
                table.prices[app], table.detail[app] = prices, detail
                table.missing[app] = [k for k in basket.item_keys() if k not in prices]
                res.why.append(self.why(f"match.by_{by}", app=self.p.label(app), n=len(prices)))
                if table.missing[app]:
                    res.why.append(self.why("match.missing", app=self.p.label(app),
                                            items=", ".join(names[k] for k in table.missing[app])))
            table.drop_unavailable()
            if table.unavailable:
                res.why.append(self.why("match.nowhere", items=", ".join(names[k] for k in table.unavailable)))
            res.output = table
        return res

    def _by_model(self, basket: Basket, cart: CartRead):
        facts = {"list": [{"key": i.key, "name": i.name, "qty": i.qty} for i in basket.items],
                 "cart": [{"line": n, "name": x.name, "count": x.count, "price": x.price}
                          for n, x in enumerate(cart.lines)]}
        reply = self.llm.complete(self.name, self.s.prompt("match"),
                                  [{"role": "user", "content": json.dumps(facts, ensure_ascii=False)}])
        if not reply.ok:
            return None
        try:
            raw = parse_json(reply.content).get("matches", [])
        except JsonError:
            return None
        keys, out, used = set(basket.item_keys()), [], set()
        for m in raw:
            try:
                idx, key = int(m.get("line")), m.get("key")
                factor = float(m.get("qty_factor") or 1)
            except (TypeError, ValueError):
                continue
            if key in keys and 0 <= idx < len(cart.lines) and idx not in used and 0.1 <= factor <= 10:
                used.add(idx)
                out.append((idx, key, factor, str(m.get("note") or "")))
        return out or None

    def _by_name(self, terms: dict[str, list[str]], cart: CartRead):
        """Best basket item per line by name or alias; each item is taken by its best-scoring line only."""
        floor = self.s.matching.get("name_score_min", 85)
        flat = [(k, t) for k, ts in terms.items() for t in ts]
        best: dict[str, tuple[float, int]] = {}
        for idx, line in enumerate(cart.lines):
            name = line.name.lower()
            hit = process.extractOne(name, [t for _, t in flat],
                                     scorer=lambda a, b, **kw: max(fuzz.token_set_ratio(a, b),
                                                                   fuzz.partial_ratio(b, a)))
            if hit and hit[1] >= floor:
                key = flat[hit[2]][0]
                if key not in best or hit[1] > best[key][0]:
                    best[key] = (hit[1], idx)
        return [(idx, key, 1.0, f"name score {score:.0f}") for key, (score, idx) in best.items()]


def _short(x: float) -> str:
    return f"{x:g}" if abs(x - round(x)) > 1e-9 else str(round(x))
