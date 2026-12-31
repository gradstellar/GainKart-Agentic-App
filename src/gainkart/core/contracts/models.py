"""What the agents pass to each other through the orchestrator. Plain dataclasses, JSON-friendly."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class BasketItem:
    key: str
    name: str
    qty: str
    protein_g_week: float | None = None
    aliases: list[str] = field(default_factory=list)   # other names in carts, e.g. curd -> dahi


@dataclass
class Basket:
    items: list[BasketItem]
    protein_g_day: float | None = None
    source: str = "model"          # model | sample | given | typed

    @classmethod
    def from_dict(cls, d: dict, source: str = "given") -> Basket:
        items = [BasketItem(key=str(i["key"]), name=str(i.get("name") or i["key"]), qty=str(i.get("qty") or ""),
                            protein_g_week=_num(i.get("protein_g_week")),
                            aliases=[str(a) for a in (i.get("aliases") or [])]) for i in d.get("items", [])]
        return cls(items=items, protein_g_day=_num(d.get("protein_g_day")), source=d.get("source", source))

    def item_keys(self) -> list[str]:
        return [i.key for i in self.items]


@dataclass
class CartLine:
    name: str
    price: float
    count: int = 1
    mrp: float | None = None


@dataclass
class CartRead:
    app: str
    lines: list[CartLine]
    item_total: float | None = None
    fees: dict[str, float | None] = field(default_factory=dict)
    files: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict) -> CartRead:
        lines = [CartLine(name=str(x.get("name", "")), price=float(_num(x.get("price")) or 0),
                          count=int(_num(x.get("count")) or 1), mrp=_num(x.get("mrp")))
                 for x in d.get("lines", []) if _num(x.get("price")) is not None]
        fees = {k: _num(v) for k, v in (d.get("fees") or {}).items()}
        return cls(app=str(d.get("app", "unknown")).lower(), lines=lines, item_total=_num(d.get("item_total")),
                   fees=fees, files=list(d.get("files", [])))


@dataclass
class BillLine:
    label: str
    amount: float


@dataclass
class Bill:
    app: str
    items_total: float
    lines: list[BillLine]
    total: float
    card: str | None = None
    keys: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    why: list[str] = field(default_factory=list)


@dataclass
class StepResult:
    step: str
    ok: bool
    output: Any = None
    why: list[str] = field(default_factory=list)
    used_model: bool = False
    ms: int = 0
    error: str | None = None


@dataclass
class Event:
    """One line of the live run feed the phone shows."""
    step: str
    status: str                    # running | progress | done | failed | skipped | finished
    why: list[str] = field(default_factory=list)
    output: Any = None
    ms: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RunContext:
    run_id: str
    images: list[tuple[str, bytes]] = field(default_factory=list)   # (file name, bytes)
    plan_text: str | None = None
    basket: Basket | None = None
    sample_carts: bool = False
    list_text: str | None = None       # the typed list, one item per line
    apps: list[str] = field(default_factory=list)      # apps picked on the phone


def _num(v) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace("₹", "").replace(",", "").strip())
    except ValueError:
        return None
