"""Cart reader agent (step 2): cart screenshots -> items, prices and fees per app (model, vision).

    each screenshot (concurrently) -> tiles -> model (prompt cart_read_vN) -> JSON -> CartRead
    screenshots of the same app are merged (you can send 2-3 per app when the cart scrolls)
    sample mode -> skills/<profile>/sample_carts/*.json, no model"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from gainkart.agents.base import BaseAgent
from gainkart.agents.cart_reader.images import to_tiles
from gainkart.core.contracts import CartRead, RunContext, StepResult
from gainkart.core.llm import JsonError, parse_json
from gainkart.core.llm.base import image_part


class CartReaderAgent(BaseAgent):
    name = "read_carts"

    def run(self, ctx: RunContext) -> StepResult:
        res = StepResult(step=self.name, ok=True)
        with self.timed(res):
            if ctx.sample_carts or not ctx.images:
                carts = self._samples()
                res.why.append(self.why("read_carts.sample", apps=", ".join(self.p.label(a) for a in carts)))
            else:
                carts = self._read_all(ctx.images, res)
                res.used_model = True
            for app, c in carts.items():
                total = c.item_total or sum(x.price for x in c.lines)
                res.why.append(self.why("read_carts.read", app=self.p.label(app), lines=len(c.lines),
                                        files=len(c.files), total=total))
            res.ok = bool(carts)
            if not carts:
                res.error = "no cart could be read"
            res.output = carts
        return res

    def _samples(self) -> dict[str, CartRead]:
        out = {}
        for app in self.p.apps:
            f = self.p.dir / "sample_carts" / f"{app}.json"
            if f.exists():
                out[app] = CartRead.from_dict(json.loads(f.read_text(encoding="utf-8")))
        return out

    def _read_one(self, name: str, raw: bytes) -> tuple[str, CartRead | None, str | None]:
        im = self.s.images
        try:
            tiles = to_tiles(raw, im.get("max_width_px", 1200), im.get("tile_height_px", 2400),
                             quality=im.get("jpeg_quality", 85))
        except Exception as e:  # noqa: BLE001 - any bad image is reported, not raised
            return name, None, f"not an image ({type(e).__name__})"
        content = [{"type": "text", "text": f"Screenshot '{name}', {len(tiles)} part(s) top to bottom."}]
        content += [image_part(t) for t in tiles]
        reply = self.llm.complete("cart_read", self.s.prompt("cart_read"), [{"role": "user", "content": content}])
        if not reply.ok:
            return name, None, reply.error
        try:
            cart = CartRead.from_dict(parse_json(reply.content))
        except (JsonError, TypeError, ValueError) as e:
            return name, None, str(e)
        cart.files = [name]
        return name, cart, None

    def _read_all(self, images: list[tuple[str, bytes]], res: StepResult) -> dict[str, CartRead]:
        with ThreadPoolExecutor(max_workers=self.s.images.get("read_concurrency", 3)) as ex:
            results = list(ex.map(lambda nb: self._read_one(*nb), images))
        carts: dict[str, CartRead] = {}
        for name, cart, err in results:
            if err or cart is None:
                res.why.append(self.why("read_carts.failed", file=name, error=err))
                continue
            if cart.app not in self.p.stores:
                res.why.append(self.why("read_carts.unknown_app", file=name))
                continue
            if cart.app in carts:                     # a second screenshot of the same cart
                have = carts[cart.app]
                seen = {(x.name, x.price) for x in have.lines}
                have.lines += [x for x in cart.lines if (x.name, x.price) not in seen]   # tiles overlap
                have.files += cart.files
                have.item_total = cart.item_total or have.item_total
                have.fees = {k: v for k, v in {**have.fees, **cart.fees}.items() if v is not None}
            else:
                carts[cart.app] = cart
        return carts
