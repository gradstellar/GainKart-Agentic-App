"""The profile pack: profile, plan, offers, store fees, reasons.

skills/<profile>/ holds the public samples. Your real details go in data/profiles/<profile>/ (git-ignored): a file
there replaces the sample of the same name, whole file, never merged.

Card and pass on/off switches flipped in the playground are kept in data/toggles.json, so the YAML you edit by
hand is never rewritten."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

PRIVATE_FILES = ("profile.yaml", "diet_plan.md", "basket.sample.yaml", "offers.yaml", "stores.yaml")


class Reasons:
    """Every 'why' sentence, from reasons.yaml. `why("offers.card_applied", app=...)`."""

    def __init__(self, data: dict):
        self.data = data

    def __call__(self, key: str, **kw) -> str:
        node = self.data
        for part in key.split("."):
            node = node[part]
        return str(node).format(**{k: _fmt(v) for k, v in kw.items()})


def _fmt(v):
    if isinstance(v, float):
        return f"{v:,.0f}" if v == round(v) else f"{v:,.2f}"
    if isinstance(v, int) and not isinstance(v, bool):
        return f"{v:,}"
    return v


@dataclass
class Profile:
    dir: Path
    me: dict
    diet_plan: str
    sample_basket: dict
    offers: dict
    stores: dict
    reasons: Reasons
    toggles_path: Path
    synonyms: list[list[str]] = field(default_factory=list)
    fixed_toggles: dict | None = None      # set while one step runs, so the file is read once

    @property
    def apps(self) -> list[str]:
        return list(self.me.get("apps") or self.stores.keys())

    def label(self, app: str) -> str:
        return self.stores.get(app, {}).get("label", app.title())

    def toggles(self) -> dict:
        if self.fixed_toggles is not None:
            return self.fixed_toggles
        try:
            return json.loads(self.toggles_path.read_text())
        except (OSError, ValueError):
            return {}

    def set_toggle(self, item_id: str, active: bool) -> None:
        t = self.toggles()
        t[item_id] = bool(active)
        self.toggles_path.parent.mkdir(parents=True, exist_ok=True)
        self.toggles_path.write_text(json.dumps(t, indent=2))

    def is_active(self, item: dict) -> bool:
        return bool(self.toggles().get(item["id"], item.get("active", True)))

    def cards(self) -> list[dict]:
        return [{**c, "active": self.is_active(c)} for c in self.offers.get("cards", [])]

    def passes(self) -> list[dict]:
        return [{**p, "active": self.is_active(p)} for p in self.offers.get("passes", [])]


def _yaml(p: Path) -> dict:
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def private_dir(skill_dir: Path, data_dir: Path) -> Path:
    return data_dir / "profiles" / skill_dir.name


def load_profile(skill_dir: Path, data_dir: Path) -> Profile:
    mine = private_dir(skill_dir, data_dir)
    src = {n: mine / n if (mine / n).is_file() else skill_dir / n for n in PRIVATE_FILES}
    return Profile(
        dir=skill_dir,
        me=_yaml(src["profile.yaml"]),
        diet_plan=re.sub(r"<!--.*?-->\s*", "", src["diet_plan.md"].read_text(encoding="utf-8"), flags=re.DOTALL),
        sample_basket=_yaml(src["basket.sample.yaml"]),
        offers=_yaml(src["offers.yaml"]),
        stores=_yaml(src["stores.yaml"]),
        reasons=Reasons(_yaml(skill_dir / "reasons.yaml")),
        toggles_path=data_dir / "toggles.json",
        synonyms=_yaml(skill_dir / "synonyms.yaml") or [],
    )
