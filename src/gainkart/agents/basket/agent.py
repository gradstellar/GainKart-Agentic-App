"""Basket agent (step 1): your diet plan -> a weekly shopping list with quantities and protein.

    list already given? -> use it
    else plan text -> model (prompt basket_vN) -> JSON -> Basket
    model off or bad answer -> skills/<profile>/basket.sample.yaml"""
from __future__ import annotations

from gainkart.agents.base import BaseAgent
from gainkart.core.contracts import Basket, RunContext, StepResult
from gainkart.core.llm import JsonError, parse_json


class BasketAgent(BaseAgent):
    name = "basket"

    def run(self, ctx: RunContext) -> StepResult:
        res = StepResult(step=self.name, ok=True)
        with self.timed(res):
            if ctx.basket and ctx.basket.items:
                res.output = ctx.basket
                res.why.append(self.why("basket.given", n=len(ctx.basket.items)))
                return res
            plan = ctx.plan_text or self.p.diet_plan
            reply = self.llm.complete(self.name, self.s.prompt("basket"),
                                      [{"role": "user", "content": f"Diet plan:\n\n{plan}"}])
            basket, err = None, reply.error
            if reply.ok:
                try:
                    basket = Basket.from_dict(parse_json(reply.content), source="model")
                    if not basket.items:
                        basket, err = None, "the answer had no items"
                except (JsonError, KeyError, TypeError, ValueError) as e:
                    err = str(e)
            if basket:
                res.used_model = True
                protein = basket.protein_g_day or sum(i.protein_g_week or 0 for i in basket.items) / 7
                basket.protein_g_day = round(protein)
                res.why.append(self.why("basket.from_model", n=len(basket.items), protein=round(protein)))
            else:
                basket = Basket.from_dict(self.p.sample_basket, source="sample")
                res.why.append(self.why("basket.fallback", n=len(basket.items)))
                res.error = err
            res.output = basket
        return res
