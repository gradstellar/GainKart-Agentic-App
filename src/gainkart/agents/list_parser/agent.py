"""List parser agent: the list you typed -> items with quantities. Code only, no model.

    "paneer 400 g"  "500g soya chunks"  "2 x 100 g greek yogurt"  "paneer 200 g x 2"   -> a real size
    "30 eggs"  "eggs 30"                                                             -> pieces
    "bread x2"  "2 packs bread"                                                      -> packs
    "bread"                                                                          -> no size (flagged later)"""
from __future__ import annotations

import re

from gainkart.agents.base import BaseAgent
from gainkart.core.contracts import Basket, BasketItem, RunContext, StepResult
from gainkart.live.units import UNIT_WORDS

_UNITS = "|".join(sorted((u for u in UNIT_WORDS if u != "eggs"), key=len, reverse=True))   # "30 eggs" is an item
_SIZE = re.compile(rf"(?:\d+(?:\.\d+)?\s*x\s*)?\d+(?:\.\d+)?\s*(?:{_UNITS})\b")
_WORD_NUMBERS = ((r"\b1/2\b|\bhalf\b", "0.5"), (r"\b1/4\b|\bquarter\b", "0.25"), (r"\b(?:a|one)\s+(?=dozen\b)", "1 "),
                 (r"(?<![\d.]\s)(?<!\d)\bdozen\b", "1 dozen"))


def parse_line(line: str) -> tuple[str, str] | None:
    """One line -> (name, qty). None when there is no item name in it."""
    t = re.sub(r"^\s*(?:[-*•]+|\d+[.)]\s)\s*", "", line.lower().replace("×", "x"))
    t = " ".join(re.sub(r"[=:]", " ", t).split())
    for pattern, number in _WORD_NUMBERS:
        t = re.sub(pattern, number, t)
    qty = ""
    if m := _SIZE.search(t):
        qty, t = m.group(0), f"{t[:m.start()]} {t[m.end():]}".strip()
        if (times := re.search(r"\bx\s*(\d+)$", t)) and "x" not in qty:
            qty, t = f"{times.group(1)} x {qty}", t[:times.start()]
    elif m := re.search(r"\bx\s*(\d+)$|^(\d+)\s*x\b", t):
        qty, t = f"{m.group(1) or m.group(2)} pack", f"{t[:m.start()]} {t[m.end():]}"
    elif m := re.search(r"^(\d+)\s+(?=\D)|\s(\d+)$", t):
        qty, t = f"{m.group(1) or m.group(2)} pcs", f"{t[:m.start()]} {t[m.end():]}"
    name = " ".join(re.sub(r"^\s*of\b", "", t).strip(" -.()").split())
    return (name[:1].upper() + name[1:], qty) if re.search(r"[a-z]", name) else None


def parse_list(text: str, synonyms: list[list[str]] | None = None) -> tuple[list[BasketItem], list[str]]:
    """The whole list -> (items, lines that could not be read). One item per line; commas also split."""
    items, unread, keys = [], [], set()
    for line in re.split(r"[\n;]|,(?!\d{3}\b)", text):
        if not line.strip():
            continue
        got = parse_line(line)
        if not got:
            unread.append(line.strip())
            continue
        name, qty = got
        base = key = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "item"
        n = 2
        while key in keys:
            key, n = f"{base}_{n}", n + 1
        keys.add(key)
        items.append(BasketItem(key=key, name=name, qty=qty, aliases=_aliases(name.lower(), synonyms or [])))
    return items, unread


def _aliases(name: str, synonyms: list[list[str]]) -> list[str]:
    out = []
    for group in synonyms:
        for word in group:
            pattern = rf"\b{re.escape(word)}(?:s|es)?\b"
            if re.search(pattern, name):
                out += [re.sub(pattern, other, name) for other in group if other != word]
                break
    return out


class ListParserAgent(BaseAgent):
    name = "parse_list"

    def run(self, ctx: RunContext) -> StepResult:
        res = StepResult(step=self.name, ok=True)
        with self.timed(res):
            items, unread = parse_list(ctx.list_text or "", self.p.synonyms)
            limit = int(self.s.live.get("max_items", 25))
            if unread:
                res.why.append(self.why("list.unread", lines=", ".join(unread)))
            if not items:
                res.ok, res.error = False, self.why("list.empty")
            elif len(items) > limit:
                res.ok, res.error = False, self.why("list.too_long", n=len(items), limit=limit)
            else:
                res.why.insert(0, self.why("list.read", n=len(items)))
                if no_size := [i.name for i in items if not i.qty]:
                    res.why.append(self.why("list.no_size", items=", ".join(no_size)))
                res.output = Basket(items=items, source="typed")
        return res
