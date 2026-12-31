"""Verdict agent (step 6): Jugaadu Pehelwan says it in plain Hinglish. Model writes words, never numbers.

Guard: every ₹ amount in the model's text must be one of the facts' amounts; otherwise the template is used."""
from __future__ import annotations

import json
import re

from gainkart.agents.base import BaseAgent
from gainkart.agents.optimiser import Plan
from gainkart.core.contracts import RunContext, StepResult
from gainkart.core.llm import JsonError, parse_json


class VerdictAgent(BaseAgent):
    name = "verdict"

    def run(self, ctx: RunContext, plan: Plan) -> StepResult:
        res = StepResult(step=self.name, ok=True)
        with self.timed(res):
            template = self._template(plan)
            if self.llm is None or not plan.winner:         # no-AI workflow, or nothing for the model to compare
                res.output = template
                res.why.append(template)
                return res
            label, w = self.p.label, plan.bills[plan.winner]
            facts = {
                "winner": label(plan.winner), "total": w.total, "card_used": w.card,
                "saved_vs_costliest": plan.saved_vs_worst, "costliest": label(plan.worst),
                "all_totals": {label(a): plan.bills[a].total for a in plan.ranking},
                "split": None if not plan.split else {
                    "apps": [label(b.app) for b in plan.split], "total": plan.split_total,
                    "saving": plan.split_saving, "recommended": plan.split_recommended,
                    "rule_min_saving": self.p.me.get("split_min_saving")},
                "reasons": plan.why,
            }
            reply = self.llm.complete(self.name, self.s.prompt("verdict"),
                                      [{"role": "user", "content": json.dumps(facts, ensure_ascii=False)}])
            text = None
            if reply.ok:
                try:
                    text = str(parse_json(reply.content).get("verdict") or "").strip() or None
                except JsonError:
                    text = None
            if text and _numbers_ok(text, facts):
                res.used_model, res.output = True, text
            else:
                res.output = template
                if text:
                    res.error = "the model's verdict had a number not in the facts; used the template"
                elif reply.error:
                    res.error = reply.error
            res.why.append(res.output)
        return res

    def _template(self, plan: Plan) -> str:
        label = self.p.label
        if plan.split_recommended:
            a, b = (label(x.app) for x in plan.split)
            if not plan.winner:
                return self.why("verdict.split_only", a=a, b=b, total=plan.split_total)
            return self.why("verdict.split", a=a, b=b, total=plan.split_total, saving=plan.split_saving,
                            app=label(plan.winner))
        if not plan.winner:
            app = plan.ranking[0]
            return self.why("verdict.closest", app=label(app), n=len(plan.bills[app].missing),
                            total=plan.bills[app].total)
        key = "verdict.fallback" if plan.worst != plan.winner else "verdict.only_one"
        return self.why(key, app=label(plan.winner), total=plan.bills[plan.winner].total,
                        saved=plan.saved_vs_worst, worst=label(plan.worst))


def _numbers_ok(text: str, facts: dict) -> bool:
    allowed = set()

    def walk(v):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            allowed.add(round(float(v), 2))
        elif isinstance(v, dict):
            [walk(x) for x in v.values()]
        elif isinstance(v, list):
            [walk(x) for x in v]
        elif isinstance(v, str):
            for m in re.findall(r"\d[\d,]*(?:\.\d+)?", v):
                allowed.add(round(float(m.replace(",", "")), 2))
    walk(facts)
    for m in re.findall(r"₹\s?(\d[\d,]*(?:\.\d+)?)", text):
        if round(float(m.replace(",", "")), 2) not in allowed:
            return False
    return True
