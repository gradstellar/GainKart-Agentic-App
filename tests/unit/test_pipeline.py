import json

from gainkart.core.contracts import Basket
from gainkart.core.llm.fake import FakeBackend
from gainkart.orchestrator import Orchestrator
from tests.conftest import MONDAY


def run(settings, profile, backend, **ctx):
    o = Orchestrator(settings, profile, backend, on=MONDAY)
    events = list(o.stream(o.new_context(sample_carts=True, **ctx)))
    return events, events[-1].output


def test_sample_run_offline_matches_design(settings, profile, fake):
    events, out = run(settings, profile, fake)
    assert [e.status for e in events if e.status != "running"] == ["done"] * 6 + ["finished"]
    totals = {a["app"]: a["total"] for a in out["apps"]}
    assert totals == {"zepto": 2027, "instamart": 2158, "blinkit": 2225}
    assert out["winner"] == "zepto" and out["saved_vs_worst"] == 198
    assert out["split"]["recommended"] is False and out["split"]["saving"] < 75
    assert "Order on Zepto" in out["verdict"]


def test_name_match_uses_aliases(settings, profile, fake):
    events, _ = run(settings, profile, fake)
    match = next(e for e in events if e.step == "match" and e.status == "done")
    assert all(not m for m in match.output["missing"].values())


def test_model_answers_are_used_when_present(settings, profile):
    basket = {"protein_g_day": 120, "items": [{"key": "eggs", "name": "Eggs", "qty": "30 pcs",
                                               "protein_g_week": 189, "aliases": ["anda"]}]}
    llm = FakeBackend({"basket": json.dumps(basket),
                       "verdict": '{"verdict": "Zepto pe le lo bhai, ₹2,027 total."}'})
    events, _ = run(settings, profile, llm, basket=None)
    b = next(e for e in events if e.step == "basket" and e.status == "done")
    assert len(b.output["items"]) == 1
    assert "match" in llm.calls and "cart_read" not in llm.calls      # sample carts: no vision call
    assert list((settings.data_dir / "runs").glob("*.json"))             # the run was saved


def test_given_basket_skips_model(settings, profile, fake):
    given = Basket.from_dict(profile.sample_basket)
    run(settings, profile, fake, basket=given)
    assert "basket" not in fake.calls


def test_split_recommended_when_it_saves_enough(settings, profile, fake):
    profile.me["split_min_saving"] = 5
    _, out = run(settings, profile, fake)
    assert out["split"]["recommended"] is True
