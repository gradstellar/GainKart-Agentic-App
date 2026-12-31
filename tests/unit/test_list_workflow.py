import itertools
import random
from contextlib import contextmanager

import pytest

from gainkart.agents.list_parser import parse_line, parse_list
from gainkart.agents.live_prices import agent as live
from gainkart.agents.matcher import PriceTable
from gainkart.agents.offers.calculator import make_bill
from gainkart.agents.optimiser import OptimiserAgent
from gainkart.core.config import LIST_WORKFLOW, load_profile, load_settings
from gainkart.live.base import LiveResult, Product
from gainkart.orchestrator import Orchestrator
from tests.conftest import MONDAY, ROOT


@pytest.mark.parametrize(("line", "want"), [
    ("paneer 400 g", ("Paneer", "400 g")), ("500g soya chunks", ("Soya chunks", "500g")),
    ("- 2 x 100 g Greek yogurt", ("Greek yogurt", "2 x 100 g")), ("paneer 200g x 2", ("Paneer", "2 x 200g")),
    ("30 eggs", ("Eggs", "30 pcs")), ("eggs 30", ("Eggs", "30 pcs")), ("a dozen bananas", ("Bananas", "1 dozen")),
    ("bread x2", ("Bread", "2 pack")), ("2 packs of bread", ("Bread", "2 packs")), ("bread", ("Bread", "")),
    ("half kg curd", ("Curd", "0.5 kg")), ("1. milk = 1 l", ("Milk", "1 l")), ("1.5 kg rice", ("Rice", "1.5 kg")),
    ("400", None), ("  ", None)])
def test_parse_line(line, want):
    assert parse_line(line) == want


def test_parse_list_commas_duplicates_and_synonyms():
    items, unread = parse_list("curd 1 kg, eggs 30\npaneer 200 g\npaneer 400 g\n###", [["curd", "dahi"]])
    assert [i.key for i in items] == ["curd", "eggs", "paneer", "paneer_2"]
    assert items[0].aliases == ["dahi"] and unread == ["###"]


class Shop:
    """A site that answers from a dict. `stop` = the status it gives instead."""

    def __init__(self, app, goods, stop=None):
        self.app, self.goods, self.stop, self.asked = app, goods, stop, []

    def prepare(self, ctx, loc):
        return "test"

    def search(self, page, query, wait_ms):
        self.asked.append(query)
        if self.stop:
            return LiveResult(self.app, query, [], self.stop, "said no")
        rows = [Product(self.app, n, pack, price) for n, pack, price in self.goods.get(query, [])]
        return LiveResult(self.app, query, rows, "ok" if rows else "no_results")


@pytest.fixture
def shops(monkeypatch):
    class Ctx:
        pages = (None,)

    @contextmanager
    def no_chrome(*a, **k):
        yield Ctx()

    def use(**sites):
        live._RECENT.clear()
        monkeypatch.setattr(live, "chrome", no_chrome)
        monkeypatch.setattr(live, "SITES", sites)
        monkeypatch.setattr(live.time, "sleep", lambda s: None)
        return sites
    return use


def run(settings, text, apps):
    class NoModel:
        def complete(self, *a):
            raise AssertionError("the list workflow must not call a model")

    o = Orchestrator(settings, load_profile(settings.skill_dir, settings.data_dir), NoModel(), on=MONDAY)
    events = list(o.stream(o.new_context(list_text=text, apps=apps)))
    return events, events[-1].output


def test_list_to_decision_without_a_model(list_settings, shops):
    shops(blinkit=Shop("blinkit", {"Paneer": [("Amul Paneer", "200 g", 100)], "Eggs": [("Eggs", "30 pcs", 210)]}),
          zepto=Shop("zepto", {"Paneer": [("Amul Paneer", "400 g", 150)], "Eggs": [("Eggs", "30 pcs", 200)]}))
    events, out = run(list_settings, "paneer 400 g\n30 eggs", ["blinkit", "zepto"])
    assert out["winner"] == "zepto" and "Order on Zepto" in out["verdict"]
    assert {a["app"]: a["items_total"] for a in out["apps"]} == {"blinkit": 410, "zepto": 350}
    assert out["picks"][0]["apps"]["blinkit"]["packs"] == 2
    assert [e for e in events if e.status == "progress"]


def test_item_nobody_has_is_left_out_not_fatal(list_settings, shops):
    shops(blinkit=Shop("blinkit", {"Paneer": [("Paneer", "400 g", 180)]}),
          zepto=Shop("zepto", {"Paneer": [("Paneer", "400 g", 150)]}))
    _, out = run(list_settings, "paneer 400 g\ndragonfruit 1 kg", ["blinkit", "zepto"])
    assert out["winner"] == "zepto" and out["unavailable"] == ["Dragonfruit"]


def test_split_when_no_app_has_everything(list_settings, shops):
    shops(blinkit=Shop("blinkit", {"Paneer": [("Paneer", "400 g", 180)]}),
          zepto=Shop("zepto", {"Eggs": [("Eggs", "30 pcs", 200)]}))
    _, out = run(list_settings, "paneer 400 g\n30 eggs", ["blinkit", "zepto"])
    assert out["winner"] is None and out["split"]["recommended"]
    assert "Split it" in out["verdict"]


@pytest.mark.parametrize("stop", ["blocked", "login_needed", "wrong_location"])
def test_app_that_says_no_is_left_out_and_not_asked_again(list_settings, shops, stop):
    s = shops(blinkit=Shop("blinkit", {"Paneer": [("Paneer", "400 g", 180)], "Eggs": [("Eggs", "30 pcs", 210)]}),
              instamart=Shop("instamart", {}, stop=stop))
    events, out = run(list_settings, "paneer 400 g\n30 eggs", ["blinkit", "instamart"])
    assert len(s["instamart"].asked) == 1
    assert [a["app"] for a in out["apps"]] == ["blinkit"] and "only app" in out["verdict"]
    assert any("left out" in w for e in events for w in e.why)


def test_no_size_compares_the_same_pack(list_settings, shops):
    """Seen live on 31 Dec: 400 g for Rs 45 was compared with 800 g for Rs 95."""
    shops(blinkit=Shop("blinkit", {"Bread": [("White Bread", "400 g", 45)]}),
          zepto=Shop("zepto", {"Bread": [("Big Bread", "800 g", 80), ("White Bread", "400 g", 42)]}))
    _, out = run(list_settings, "bread", ["blinkit", "zepto"])
    row = out["picks"][0]
    assert row["assumed"] == "400 g" and row["apps"]["zepto"]["cost"] == 42 and not row["apps"]["zepto"]["check"]
    _, out = run(list_settings, "bread x2", ["blinkit", "zepto"])
    assert out["picks"][0]["apps"]["blinkit"]["cost"] == 90 and out["picks"][0]["apps"]["zepto"]["cost"] == 80


def test_unmatched_sizes_are_flagged(list_settings, shops):
    shops(blinkit=Shop("blinkit", {"Bananas": [("Banana", "500 g", 45)]}))
    _, out = run(list_settings, "6 bananas", ["blinkit"])
    assert out["picks"][0]["apps"]["blinkit"]["check"]


def test_raw_banana_is_not_a_banana(list_settings, shops):
    shops(blinkit=Shop("blinkit", {"Bananas": [("Raw Banana", "3 pcs", 20), ("Banana Robusta", "6 pcs", 48)]}))
    _, out = run(list_settings, "6 bananas", ["blinkit"])
    assert out["picks"][0]["apps"]["blinkit"]["name"] == "Banana Robusta"


def test_second_run_reuses_prices(list_settings, shops):
    s = shops(blinkit=Shop("blinkit", {"Paneer": [("Paneer", "400 g", 180)]}))
    run(list_settings, "paneer 400 g", ["blinkit"])
    run(list_settings, "paneer 200 g", ["blinkit"])
    assert s["blinkit"].asked == ["Paneer"]


@pytest.mark.parametrize(("text", "apps"), [("", ["blinkit"]), ("paneer", []), ("paneer", ["nope"])])
def test_nothing_to_do_fails_clearly(list_settings, shops, text, apps):
    shops(blinkit=Shop("blinkit", {}))
    events, out = run(list_settings, text, apps)
    assert [e for e in events if e.status == "failed"] and out["apps"] == []


def test_workflow_switch():
    s = load_settings(ROOT)
    assert s.workflow == LIST_WORKFLOW and s.ai is False
    with pytest.raises(ValueError, match="unknown workflow"):
        load_settings(ROOT, "Nope")


def test_split_is_the_cheapest_possible(settings, profile, fake):
    rng, opt = random.Random(7), OptimiserAgent(settings, profile, fake)
    for _ in range(25):
        keys = [f"i{k}" for k in range(rng.randint(2, 7))]
        table = PriceTable(prices={a: {k: float(rng.randint(5, 300)) for k in keys} for a in profile.apps})
        got = round(sum(b.total for b in opt._best_split(table, keys, MONDAY)), 2)
        best = min(round(make_bill(a, {k: table.prices[a][k] for k in part}, profile, on=MONDAY).total
                         + make_bill(b, {k: table.prices[b][k] for k in keys if k not in part}, profile, on=MONDAY).total, 2)
                   for a, b in itertools.combinations(profile.apps, 2)
                   for n in range(1, len(keys)) for part in itertools.combinations(keys, n))
        assert got == best
