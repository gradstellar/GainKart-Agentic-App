from gainkart.agents.offers.calculator import make_bill
from tests.conftest import MONDAY


def test_zepto_card_offer_capped(profile):
    b = make_bill("zepto", {"a": 2162}, profile, on=MONDAY)
    assert b.card == "HDFC Millennia"
    assert b.total == 2162 + 15 - 150            # 10% = 216.2, capped at 150


def test_below_min_order_no_offer_and_small_cart_fees(profile):
    b = make_bill("instamart", {"a": 90}, profile, on=MONDAY)
    labels = {x.label: x.amount for x in b.lines}
    assert b.card is None
    assert labels["Delivery fee"] == 30 and labels["Small cart fee"] == 35
    assert any("needs ₹1,499+" in w for w in b.why)


def test_cashback_is_a_note_not_a_discount(profile):
    b = make_bill("blinkit", {"a": 2214}, profile, on=MONDAY)
    assert b.total == 2214 + 11
    assert any("cashback later" in w for w in b.why)


def test_pass_waives_delivery(profile):
    profile.set_toggle("zepto_pass", True)
    b = make_bill("zepto", {"a": 50}, profile, on=MONDAY)
    assert "Delivery fee" not in {x.label for x in b.lines}
    assert any("Zepto Pass waives" in w for w in b.why)


def test_switched_off_card_is_ignored(profile):
    profile.set_toggle("hdfc_millennia", False)
    assert make_bill("zepto", {"a": 2162}, profile, on=MONDAY).card is None


def test_wrong_day(profile):
    profile.offers["cards"][0]["offers"][0]["days"] = ["Fri", "Sat", "Sun"]
    b = make_bill("zepto", {"a": 2162}, profile, on=MONDAY)
    assert b.card is None and any("works only on Fri, Sat, Sun" in w for w in b.why)


def test_screenshot_fees_win(profile):
    b = make_bill("zepto", {"a": 2162}, profile, on=MONDAY, screenshot_fees={"handling": 9.99, "delivery": 0})
    assert {x.label: x.amount for x in b.lines}["Handling fee"] == 9.99
