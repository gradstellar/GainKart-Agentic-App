"""`gainkart live`: print live prices per item and app, save them to data/live/<time>.json."""
from __future__ import annotations

import json
import time

from gainkart.agents.live_prices import LivePricesAgent
from gainkart.core.config import load_profile
from gainkart.core.contracts import Basket, BasketItem
from gainkart.live.browser import chrome

HOME = {"blinkit": "https://blinkit.com/", "zepto": "https://www.zepto.com/",
        "instamart": "https://www.swiggy.com/instamart"}


def live(s, a) -> None:
    p = load_profile(s.skill_dir, s.data_dir)
    apps = [x.strip() for x in a.apps.split(",") if x.strip()] or s.live.get("apps")
    if a.setup:
        for app in apps:
            with chrome(s.data_dir / "browser" / app, headless=False) as ctx:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.set_viewport_size({"width": 1100, "height": 850})
                page.evaluate("() => window.moveTo(80, 40)")
                page.goto(HOME[app])
                print(f"{app}: set your delivery location and log in, then close the window to save.", flush=True)
                page.wait_for_event("close", timeout=0)
        return
    if a.items:
        items = []
        for raw in a.items:
            name, _, qty = raw.partition("=")
            items.append(BasketItem(key=name.strip().lower().replace(" ", "_"), name=name.strip(), qty=qty.strip()))
        basket = Basket(items=items, source="given")
    else:
        basket = Basket.from_dict(p.sample_basket, source="sample")

    t0 = time.time()
    agent = LivePricesAgent(s, p)
    out = agent.run(basket, apps, on_event=lambda app, item, st: print(f"  {app:9} {item:16} {st}", flush=True)
                    if st != "searching" else None)
    out["took_s"] = round(time.time() - t0, 1)
    d = s.data_dir / "live"
    d.mkdir(parents=True, exist_ok=True)
    f = d / (time.strftime("%Y%m%d-%H%M%S") + ".json")
    f.write_text(json.dumps(out, indent=1, ensure_ascii=False))

    print("\nLocation:", "; ".join(f"{k}: {v}" for k, v in out["location"].items()))
    for row in out["items"].values():
        it = row["item"]
        print(f"\n{it['name']} · plan {it['qty'] or '-'}")
        for app, r in row["apps"].items():
            if not r["options"]:
                print(f"  {app:9} {r['status']}{': ' + r['note'] if r.get('note') else ''}")
                continue
            o = r["options"][0]
            mrp = f" (MRP ₹{o['mrp']:g}, {o['off_pct']}% off)" if o["off_pct"] else ""
            buy = f"{o['packs']} × " if o["packs"] > 1 else ""
            stock = "" if o["in_stock"] else "  OUT OF STOCK"
            print(f"  {app:9} ₹{o['cost']:>7,.2f}  {buy}{o['name']} [{o['pack']}] ₹{o['price']:g}{mrp}{stock}")
    totals = {app: sum(r["apps"][app]["options"][0]["cost"] for r in out["items"].values()
                       if r["apps"].get(app, {}).get("options")) for app in apps}
    found = {app: sum(1 for r in out["items"].values() if r["apps"].get(app, {}).get("options")) for app in apps}
    print("\nItem totals (shelf price, before fees and cards):")
    for app in apps:
        print(f"  {app:9} ₹{totals[app]:>9,.2f}  ({found[app]}/{len(out['items'])} items found)")
    print(f"\nsaved {f.relative_to(s.root)} · {out['took_s']} s")
