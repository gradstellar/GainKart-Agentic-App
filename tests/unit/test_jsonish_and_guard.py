import pytest

from gainkart.agents.verdict.agent import _numbers_ok
from gainkart.core.llm import JsonError, parse_json


def test_parse_json_strips_think_and_fences():
    assert parse_json('<think>hmm {"x":1}</think>```json\n{"a": 2}\n```') == {"a": 2}


@pytest.mark.parametrize("bad", ["", "no json here", "[1,2]", '{"a": }'])
def test_parse_json_errors(bad):
    with pytest.raises(JsonError):
        parse_json(bad)


def test_verdict_guard_blocks_invented_numbers():
    facts = {"total": 2027.0, "saved": 198.0, "reasons": ["HDFC gives 10% off up to ₹150"]}
    assert _numbers_ok("Zepto pe ₹2,027, ₹198 bache, HDFC ka ₹150 off", facts)
    assert not _numbers_ok("Zepto pe ₹1,999 only!", facts)
