"""Offers agent (step 4): the final bill for each app if you order the whole list there. Code, no model.

When the screenshot shows the fees for that full cart, those fees are used instead of stores.yaml."""
from __future__ import annotations

from datetime import date

from gainkart.agents.base import BaseAgent
from gainkart.agents.matcher import PriceTable
from gainkart.agents.offers.calculator import make_bill
from gainkart.core.contracts import CartRead, RunContext, StepResult


class OffersAgent(BaseAgent):
    name = "offers"

    def run(self, ctx: RunContext, table: PriceTable, carts: dict[str, CartRead],
            on: date | None = None) -> StepResult:
        res = StepResult(step=self.name, ok=True)
        with self.timed(res):
            bills = {}
            for app, prices in table.prices.items():
                fees = carts[app].fees if app in carts else None
                use_shot = bool(fees and any(v is not None for v in fees.values())) and not table.missing[app]
                bills[app] = make_bill(app, prices, self.p, on=on, screenshot_fees=fees if use_shot else None,
                                       missing=table.missing[app])
                res.why += bills[app].why
            res.output = bills
        return res
