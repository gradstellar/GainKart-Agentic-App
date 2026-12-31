"""Live prices agent: for each item on the list, search each app live and pick the product that buys the plan's
quantity for the least money. Code only, no model.

    per app (one Chrome profile each, sequential, a pause between searches):
      search page -> products (name, pack, price, MRP, stock)
    per item: keep products whose name matches the item (name or alias), in stock first,
      cost = packs needed for the plan quantity x price   (2 x 200 g paneer for a 400 g plan)
      cheapest cost wins; when sizes can't be compared, the lowest price per unit wins"""
from __future__ import annotations

import math
import re
import time
from dataclasses import asdict

from rapidfuzz import fuzz

from gainkart.core.contracts import Basket, BasketItem
from gainkart.live.base import LiveResult, Product
from gainkart.live.browser import chrome
from gainkart.live.sites import SITES
from gainkart.live.units import parse_qty


def _words(t: str) -> list[str]:
    return re.findall(r"[a-z]+", t.lower())


def _covers(term: str, product_words: list[str]) -> bool:
    """Every word of the term is in the product name (fuzzy, so yogurt = yoghurt, egg = eggs)."""
    return all(any(w == p or (len(w) > 3 and (p.startswith(w) or w.startswith(p) and len(p) > 3))
                   or fuzz.ratio(w, p) >= 85 for p in product_words) for w in _words(term))


def pick(item: BasketItem, products: list[Product], avoid: list[str] | None = None, keep: int = 3) -> list[dict]:
    """Rank products for one item. Each row: product, packs, cost for the plan quantity."""
    terms = [item.name, *item.aliases]
    asked = set(_words(" ".join(terms)))
    avoid = [a for a in (avoid or []) if a not in asked]
    need = parse_qty(item.qty)
    rows = []
    for p in products:
        words = _words(p.name)
        if not any(_covers(t, words) for t in terms) or any(a in words for a in avoid):
            continue
        have = parse_qty(p.pack)
        packs, comparable = 1, False
        if need and have and need.unit == have.unit and have.amount:
            packs, comparable = max(1, math.ceil(need.amount / have.amount - 1e-9)), True
        rows.append({"product": p, "packs": packs, "cost": round(packs * p.price, 2),
                     "comparable": comparable, "per_unit": p.per_unit()})
    rows.sort(key=lambda r: (not r["product"].in_stock, not r["comparable"],
                             r["cost"] if r["comparable"] else (r["per_unit"] or (r["product"].price, ""))[0]))
    return rows[:keep]


class LivePricesAgent:
    name = "live_prices"

    def __init__(self, settings, profile):
        self.s, self.p = settings, profile
        self.cfg = settings.live if hasattr(settings, "live") else {}

    def run(self, basket: Basket, apps: list[str] | None = None, on_event=None) -> dict:
        cfg = self.cfg
        apps = apps or cfg.get("apps", list(SITES))
        say = on_event or (lambda *_: None)
        out = {"location": {}, "items": {i.key: {"item": asdict(i), "apps": {}} for i in basket.items}}
        for app in apps:
            site = SITES[app]
            with chrome(self.s.data_dir / "browser" / app, headless=cfg.get("headless", False)) as ctx:
                out["location"][app] = site.prepare(ctx, self.p.me.get("location", {}))
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                for n, item in enumerate(basket.items):
                    say(app, item.name, "searching")
                    try:
                        res = site.search(page, item.name, cfg.get("page_wait_ms", 6000))
                    except Exception as e:  # noqa: BLE001 - one bad page must not stop the list
                        res = LiveResult(app, item.name, [], "error", f"{type(e).__name__}: {e}"[:200])
                    rows = pick(item, res.products, cfg.get("avoid_words", []), cfg.get("candidates", 3))
                    out["items"][item.key]["apps"][app] = {
                        "status": res.status if (rows or res.status != "ok") else "no_match", "note": res.note,
                        "found": len(res.products),
                        "options": [{**asdict(r["product"]), "packs": r["packs"],
                                     "cost": r["cost"], "comparable": r["comparable"], "per_unit": r["per_unit"],
                                     "off_pct": r["product"].off_pct} for r in rows]}
                    say(app, item.name, out["items"][item.key]["apps"][app]["status"])
                    if res.location:
                        out["location"][app] = res.location
                    if res.status in ("blocked", "login_needed"):   # the site said no; don't keep knocking
                        for rest in basket.items[n + 1:]:
                            out["items"][rest.key]["apps"][app] = {"status": "blocked", "note": res.note,
                                                                   "found": 0, "options": []}
                        break
                    time.sleep(cfg.get("pause_s", 1.5))
        return out
