from gainkart.agents.live_prices import pick
from gainkart.core.contracts import BasketItem
from gainkart.live import sites
from gainkart.live.base import Product
from gainkart.live.units import parse_qty

AVOID = ["flavoured", "chocolate", "strawberry", "dressing"]


def P(name, pack, price, stock=True):
    return Product("blinkit", name, pack, price, in_stock=stock)


def test_units():
    assert parse_qty("1 pack (200 g)").amount == 200
    assert parse_qty("1 kg").amount == 1000 and parse_qty("1 kg").unit == "g"
    assert parse_qty("2 x 100 g").amount == 200
    assert parse_qty("30 pcs").unit == "pc"


def test_every_word_must_match():
    item = BasketItem("chicken_breast", "Chicken breast", "1 kg", aliases=["chicken boneless"])
    rows = pick(item, [P("Abis Pro Chicken Gizzard", "250 g", 69), P("Licious Chicken Breast Boneless", "450 g", 289)],
                AVOID)
    assert [r["product"].name for r in rows] == ["Licious Chicken Breast Boneless"]
    assert rows[0]["packs"] == 3 and rows[0]["cost"] == 867


def test_flavoured_skipped_unless_asked():
    item = BasketItem("greek_yogurt", "Greek yogurt", "4 x 100 g")
    rows = pick(item, [P("Milky Mist Strawberry Flavoured Greek Yogurt", "100 g", 31),
                       P("Epigamia Greek Yogurt Natural", "90 g", 45)], AVOID)
    assert [r["product"].name for r in rows] == ["Epigamia Greek Yogurt Natural"]


def test_alias_counts_and_unrelated_dropped():
    item = BasketItem("spinach", "Spinach", "2 bunches", aliases=["palak"])
    rows = pick(item, [P("MasterChow Roasted Sesame Salad Dressing", "200 x 1 pcs", 169),
                       P("Palak (Spinach)", "1 bunch", 25)], AVOID)
    assert [r["product"].name for r in rows] == ["Palak (Spinach)"] and rows[0]["cost"] == 50


def test_cheapest_for_plan_quantity_and_stock_first():
    item = BasketItem("paneer", "Paneer", "400 g")
    rows = pick(item, [P("Amul Paneer", "200 g", 95), P("Gowardhan Paneer", "400 g", 175),
                       P("Cheap Paneer", "400 g", 150, stock=False)], AVOID)
    assert rows[0]["product"].name == "Gowardhan Paneer" and rows[0]["cost"] == 175
    assert rows[-1]["product"].name == "Cheap Paneer"


def test_blinkit_prices_from_another_place_are_refused(monkeypatch):
    """Seen live on 31 Dec: Blinkit kept searching the old saved location after profile.yaml changed."""
    class Ctx:
        def add_cookies(self, c): ...
        def add_init_script(self, s): ...

    body = {"cart_item": {"product_id": 1, "unit": "200 g", "price": 90, "display_name": "Paneer", "inventory": 5}}
    b = sites.Blinkit()
    b.prepare(Ctx(), {"lat": 19.05, "lon": 72.85})
    for lat, status in (("19.0912", "wrong_location"), ("19.0501", "ok")):
        def fake(page, url, part, wait, hdr, lat=lat):
            hdr.update(lat=lat, lon="72.85")
            return [body], 200, ""
        monkeypatch.setattr(sites, "search_json", fake)
        assert b.search(None, "paneer", 0).status == status
