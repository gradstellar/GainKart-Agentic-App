"""Pack sizes: '200 g', '1 kg', '1 pack (200 g)', '30 pcs', '500 ml', '2 x 100 g', '1 bunch' -> a comparable Qty."""
from __future__ import annotations

import re
from dataclasses import dataclass

_UNIT = {"g": ("g", 1), "gm": ("g", 1), "gms": ("g", 1), "gram": ("g", 1), "grams": ("g", 1), "kg": ("g", 1000),
         "ml": ("ml", 1), "l": ("ml", 1000), "ltr": ("ml", 1000), "litre": ("ml", 1000), "liter": ("ml", 1000),
         "pc": ("pc", 1), "pcs": ("pc", 1), "piece": ("pc", 1), "pieces": ("pc", 1), "pack": ("pack", 1),
         "packs": ("pack", 1), "packet": ("pack", 1), "packets": ("pack", 1), "pkt": ("pack", 1), "dozen": ("pc", 12),
         "bunch": ("bunch", 1), "bunches": ("bunch", 1), "unit": ("pc", 1), "units": ("pc", 1), "eggs": ("pc", 1)}

UNIT_WORDS = tuple(_UNIT)


@dataclass(frozen=True)
class Qty:
    amount: float
    unit: str        # g | ml | pc | bunch | pack

    def per(self) -> str:
        return {"g": "100 g", "ml": "100 ml"}.get(self.unit, "1 " + self.unit)

    def base(self) -> float:
        return self.amount / 100 if self.unit in ("g", "ml") else self.amount


def parse_qty(text: str | None) -> Qty | None:
    """The last real size wins ('1 pack (200 g)' -> 200 g); 'A x N unit' multiplies; 'pack' only if nothing else."""
    if not text:
        return None
    real, pack = None, None
    for m in re.finditer(r"(?:(\d+(?:\.\d+)?)\s*x\s*)?(\d+(?:\.\d+)?)\s*([a-z]+)", text.lower().replace("×", "x")):
        mult, n, u = m.group(1), float(m.group(2)), m.group(3)
        if u not in _UNIT:
            continue
        unit, f = _UNIT[u]
        q = Qty(n * f * (float(mult) if mult else 1), unit)
        if unit == "pack":
            pack = q
        else:
            real = q
    return real or pack
