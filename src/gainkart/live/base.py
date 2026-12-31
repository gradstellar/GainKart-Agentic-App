from __future__ import annotations

from dataclasses import dataclass, field

from gainkart.live.units import parse_qty


@dataclass
class Product:
    app: str
    name: str
    pack: str
    price: float
    mrp: float | None = None
    in_stock: bool = True
    brand: str | None = None
    extra: dict = field(default_factory=dict)     # e.g. zepto_pass_price

    @property
    def off_pct(self) -> int:
        return round((1 - self.price / self.mrp) * 100) if self.mrp and self.mrp > self.price else 0

    def per_unit(self) -> tuple[float, str] | None:
        q = parse_qty(self.pack)
        if not q or not q.base():
            return None
        return round(self.price / q.base(), 2), q.per()


@dataclass
class LiveResult:
    app: str
    query: str
    products: list[Product]
    status: str = "ok"            # ok | blocked | login_needed | wrong_location | no_results | error
    note: str | None = None
    location: str | None = None
