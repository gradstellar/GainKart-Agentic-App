"""The bill for one app and one set of items: fees, passes, the best card offer. Pure code, no model.

Order: item total -> handling -> delivery (free above a limit) -> small-cart fee -> best instant card offer
(percent of the item total, capped, with a minimum order and optional days). Cashback offers are a note only."""
from __future__ import annotations

from datetime import date

from gainkart.core.config.profile import Profile
from gainkart.core.contracts import Bill, BillLine

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def make_bill(app: str, prices: dict[str, float], profile: Profile, *, on: date | None = None,
              screenshot_fees: dict | None = None, missing: list[str] | None = None) -> Bill:
    why, label = profile.reasons, profile.label(app)
    store = profile.stores.get(app, {})
    items_total = round(sum(prices.values()), 2)
    waived = {f for p in profile.passes() if p["active"] and p.get("app") == app for f in p.get("waives", [])}
    pass_names = {f: p["name"] for p in profile.passes() if p["active"] and p.get("app") == app
                  for f in p.get("waives", [])}
    notes: list[str] = []

    if screenshot_fees:
        fees = {k: float(v) for k, v in screenshot_fees.items() if v}
        notes.append(why("offers.screenshot_fees", app=label))
    else:
        fees = {"handling": float(store.get("handling_fee", 0))}
        if items_total < store.get("free_delivery_above", 0):
            fees["delivery"] = float(store.get("delivery_fee", 0))
        if items_total < store.get("small_cart_below", 0):
            fees["small_cart"] = float(store.get("small_cart_fee", 0))
        for f in list(fees):
            if f in waived and fees[f]:
                notes.append(why("offers.pass_waived", app=label, pass_name=pass_names[f], fee=f.replace("_", " ")))
                fees[f] = 0.0

    lines = [BillLine("Item total", items_total)]
    names = {"handling": "Handling fee", "delivery": "Delivery fee", "small_cart": "Small cart fee",
             "other": "Other charges"}
    lines += [BillLine(names.get(k, k.title()), v) for k, v in fees.items() if v]

    card, discount, cashback = _best_offer(app, items_total, profile, on or date.today(), notes)
    if discount:
        lines.append(BillLine(f"{card['name']} offer", -discount))
    if cashback:
        notes.append(why("offers.cashback_note", app=label, card=cashback[0], amount=cashback[1]))
    total = round(sum(x.amount for x in lines), 2)
    return Bill(app=app, items_total=items_total, lines=lines, total=total,
                card=card["name"] if discount else None, keys=sorted(prices), missing=list(missing or []),
                why=notes)


def _best_offer(app, base, profile: Profile, on: date, notes: list[str]):
    why, label, day = profile.reasons, profile.label(app), DAYS[on.weekday()]
    best, best_amt, cash = None, 0.0, None
    tried = False
    for card in profile.cards():
        if not card["active"]:
            continue
        for o in card.get("offers", []):
            if o.get("app") not in (app, "any"):
                continue
            amount = _amount(o, base)
            if o.get("kind", "instant") == "cashback":
                if base >= o.get("min_order", 0) and amount and (not cash or amount > cash[1]):
                    cash = (card["name"], amount)
                continue
            tried = True
            if o.get("days") and day not in o["days"]:
                notes.append(why("offers.card_wrong_day", app=label, card=card["name"], days=", ".join(o["days"])))
                continue
            if base < o.get("min_order", 0):
                notes.append(why("offers.card_below_min", app=label, card=card["name"],
                                 min_order=o["min_order"], base=base))
                continue
            if amount > best_amt:
                best, best_amt, best_o = card, amount, o
    if best:
        notes.append(why("offers.card_applied", app=label, card=best["name"], percent=best_o.get("percent", 0),
                         cap=best_o.get("cap", 0), min_order=best_o.get("min_order", 0), amount=best_amt))
    elif not tried:
        notes.append(why("offers.no_card", app=label))
    return best, best_amt, cash


def _amount(o: dict, base: float) -> float:
    if "flat" in o:
        amt = float(o["flat"])
    else:
        amt = base * float(o.get("percent", 0)) / 100
    if o.get("cap"):
        amt = min(amt, float(o["cap"]))
    return round(amt, 2)
