"""Live prices agent: for each item on the list, search each app live and pick the product that buys the wanted
quantity for the least money. Code only, no model.

    apps side by side (one Chrome profile each); inside one app: one search at a time, with a pause
      search page -> products (name, pack, price, MRP, stock), kept for live.reuse_min minutes
    per item: keep products whose name matches the item (name or alias), in stock first,
      cost = packs needed for the quantity x price   (2 x 200 g paneer for 400 g)
      cheapest cost wins; when sizes can't be compared, the lowest price per unit wins and the row says so
    no size given: the pack size most of the apps sell is used for all of them, so 400 g is never compared with 800 g"""
from __future__ import annotations

import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace

from rapidfuzz import fuzz

from gainkart.agents.matcher import PriceTable
from gainkart.core.contracts import Basket, BasketItem
from gainkart.live.base import LiveResult, Product
from gainkart.live.browser import chrome
from gainkart.live.sites import SITES
from gainkart.live.units import parse_qty

STOPPED = ("blocked", "login_needed")          # the site said no: stop asking, and leave the app out
_BUSY = threading.Lock()                       # a Chrome profile can only be open once
_RECENT: dict[tuple, tuple[float, LiveResult]] = {}


def _words(t: str) -> list[str]:
    return re.findall(r"[a-z]+", t.lower())


def _covers(term: str, product_words: list[str]) -> bool:
    """Every word of the term is in the product name (fuzzy, so yogurt = yoghurt, egg = eggs)."""
    return all(any(w == p or (len(w) > 3 and (p.startswith(w) or w.startswith(p) and len(p) > 3))
                   or fuzz.ratio(w, p) >= 85 for p in product_words) for w in _words(term))


def matching(item: BasketItem, products: list[Product], avoid: list[str] | None = None) -> list[Product]:
    terms = [item.name, *item.aliases]
    asked = set(_words(" ".join(terms)))
    avoid = [a for a in (avoid or []) if a not in asked]
    named = [(p, _words(p.name)) for p in products]
    return [p for p, words in named if any(_covers(t, words) for t in terms) and not any(a in words for a in avoid)]


def common_size(item: BasketItem, by_app: dict[str, list[Product]], avoid: list[str] | None = None) -> str | None:
    """For an item with no size: the pack size the most apps have in stock (within 10%), the one the shops rank
    highest when several tie. 'bread x2' doubles it."""
    need = parse_qty(item.qty)
    if need and need.unit != "pack":
        return None
    sizes = {}                                              # app -> [(rank, Qty)]
    for app, products in by_app.items():
        found = [(n, parse_qty(p.pack)) for n, p in enumerate(matching(item, products, avoid)) if p.in_stock]
        sizes[app] = [(n, q) for n, q in found if q and q.unit != "pack" and q.amount]
    best = None
    for _, want in (x for rows in sizes.values() for x in rows):
        hits = [min(((n, q) for n, q in rows if q.unit == want.unit and abs(q.amount - want.amount) <= want.amount * 0.1),
                    default=None, key=lambda x: x[0]) for rows in sizes.values()]
        hits = [h for h in hits if h]
        score = (-len(hits), sum(n for n, _ in hits))
        if best is None or score < best[0]:
            best = (score, min(q.amount for _, q in hits), want.unit)
    return f"{best[1] * (need.amount if need else 1):g} {best[2]}" if best else None


def pick(item: BasketItem, products: list[Product], avoid: list[str] | None = None, keep: int = 3) -> list[dict]:
    """Rank products for one item. Each row: product, packs, cost, and `check` when sizes could not be compared."""
    need = parse_qty(item.qty)
    rows = []
    for p in matching(item, products, avoid):
        have = parse_qty(p.pack)
        packs, comparable = 1, False
        if need and have and need.unit == have.unit and have.amount:
            packs, comparable = max(1, math.ceil(need.amount / have.amount - 1e-9)), True
        elif need and need.unit in ("pack", "bunch"):
            packs = max(1, math.ceil(need.amount))
        check = None if comparable else "no_size" if not need or need.unit == "pack" else "other_unit"
        rows.append({"product": p, "packs": packs, "cost": round(packs * p.price, 2),
                     "comparable": comparable, "per_unit": p.per_unit(), "check": check})
    rows.sort(key=lambda r: (not r["product"].in_stock, not r["comparable"],
                             r["cost"] if r["comparable"] else (r["per_unit"] or (r["product"].price, ""))[0]))
    return rows[:keep]


def to_table(out: dict, apps: list[str]) -> PriceTable:
    """The best in-stock option per item and app, as the price table the offers step reads."""
    table = PriceTable()
    for app in apps:
        cells = {k: row["apps"][app] for k, row in out["items"].items()}
        if any(c["status"] in STOPPED for c in cells.values()):
            continue                                       # half a list from one app is not a fair price
        prices = {k: c["options"][0]["cost"] for k, c in cells.items() if c["status"] == "ok"}
        if prices:
            table.prices[app] = prices
            table.missing[app] = [k for k in cells if k not in prices]
    table.drop_unavailable()
    return table


class LivePricesAgent:
    name = "live_prices"

    def __init__(self, settings, profile):
        self.s, self.p = settings, profile
        self.cfg = settings.live if hasattr(settings, "live") else {}

    def run(self, basket: Basket, apps: list[str] | None = None, on_event=None) -> dict:
        apps = apps or self.cfg.get("apps", list(SITES))
        say = on_event or (lambda *_: None)
        if not _BUSY.acquire(blocking=False):
            raise RuntimeError(self.p.reasons("live.busy"))
        try:
            with ThreadPoolExecutor(max_workers=len(apps)) as ex:
                done = dict(zip(apps, ex.map(lambda a: self._one_app(a, basket, say), apps), strict=True))
        finally:
            _BUSY.release()
        out = {"location": {a: loc for a, (loc, _) in done.items()},
               "items": {}}
        for item in basket.items:
            found = {app: results[item.key] for app, (_, results) in done.items()}
            size = common_size(item, {a: r.products for a, r in found.items()}, self.cfg.get("avoid_words", []))
            sized = replace(item, qty=size) if size else item
            out["items"][item.key] = {"item": asdict(item), "assumed": size,
                                      "apps": {app: self._cell(sized, r) for app, r in found.items()}}
        return out

    # ------------------------------------------------------------------ one app
    def _one_app(self, app: str, basket: Basket, say) -> tuple[str, dict[str, LiveResult]]:
        cfg, loc = self.cfg, self.p.me.get("location", {})
        spot = (loc.get("lat"), loc.get("lon"))
        fresh_s = float(cfg.get("reuse_min", 15)) * 60
        results: dict[str, LiveResult] = {}
        where = str(loc.get("label", ""))
        for item in basket.items:
            hit = _RECENT.get((app, spot, item.name.lower()))
            if hit and time.time() - hit[0] < fresh_s:
                results[item.key] = hit[1]
                say(app, item.name, "reused")
        todo = [i for i in basket.items if i.key not in results]
        if not todo:
            return where, results
        try:
            with chrome(self.s.data_dir / "browser" / app, headless=cfg.get("headless", False)) as ctx:
                where = SITES[app].prepare(ctx, loc)
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                for n, item in enumerate(todo):
                    say(app, item.name, "searching")
                    try:
                        res = SITES[app].search(page, item.name, cfg.get("page_wait_ms", 6000))
                    except Exception as e:  # noqa: BLE001 - one bad page must not stop the list
                        res = LiveResult(app, item.name, [], "error", f"{type(e).__name__}: {e}"[:200])
                    results[item.key] = res
                    if res.status == "ok":
                        _RECENT[(app, spot, item.name.lower())] = (time.time(), res)
                    say(app, item.name, res.status)
                    where = res.location or where
                    if res.status in STOPPED:              # don't keep knocking
                        for rest in todo[n + 1:]:
                            results[rest.key] = LiveResult(app, rest.name, [], res.status, res.note)
                        break
                    if n < len(todo) - 1:
                        time.sleep(cfg.get("pause_s", 1.5))
        except Exception as e:  # noqa: BLE001 - Chrome missing or its profile is open: report this app, keep the others
            for item in todo:
                results.setdefault(item.key, LiveResult(app, item.name, [], "error", f"{type(e).__name__}: {e}"[:200]))
        return where, results

    def _cell(self, item: BasketItem, res: LiveResult) -> dict:
        rows = pick(item, res.products, self.cfg.get("avoid_words", []), self.cfg.get("candidates", 3))
        status = res.status
        if status == "ok":
            status = "no_match" if not rows else "ok" if rows[0]["product"].in_stock else "out_of_stock"
        return {"status": status, "note": res.note, "found": len(res.products),
                "options": [{**asdict(r["product"]), "packs": r["packs"], "cost": r["cost"], "check": r["check"],
                             "comparable": r["comparable"], "per_unit": r["per_unit"],
                             "off_pct": r["product"].off_pct} for r in rows]}
