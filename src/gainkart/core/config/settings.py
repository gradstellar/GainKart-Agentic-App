"""Runtime settings: config/gainkart.yaml plus model settings from .env."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

LIST_WORKFLOW = "ListParsingAgentWorkflow"
SCAN_WORKFLOW = "ScannedList-Intelligent-AgentWorkflow"
ROOT = Path(__file__).resolve().parents[4]


@dataclass
class Settings:
    root: Path
    profile: str
    agent_name: str
    steps: list[dict]
    prompts: dict[str, str]
    matching: dict
    images: dict
    playground: dict
    live: dict = field(default_factory=dict)
    backend: str = "glimmer"
    llm_urls: list[str] = field(default_factory=list)
    llm_model: str = "muse-glimmer"
    llm_timeout_s: float = 180
    llm_max_tokens: int = 4096
    llm_api_key: str | None = None
    workflow: str = ""
    ai: bool = True                        # false: the workflow never calls a model
    data_root: Path | None = None          # tests point this at a temp folder

    @property
    def data_dir(self) -> Path:
        return self.data_root or self.root / "data"

    @property
    def skill_dir(self) -> Path:
        return self.root / "skills" / self.profile

    def step_enabled(self, name: str) -> bool:
        return any(s["name"] == name and s.get("enabled", True) for s in self.steps)

    def prompt(self, task: str) -> str:
        return (self.root / "prompts" / f"{self.prompts[task]}.md").read_text(encoding="utf-8")


def load_settings(root: Path | None = None, workflow: str | None = None, **overrides) -> Settings:
    root = root or ROOT
    load_dotenv(root / ".env", override=False)
    cfg = yaml.safe_load((root / "config" / "gainkart.yaml").read_text(encoding="utf-8"))
    name = workflow or cfg["workflow-select"]
    if name not in cfg["workflows"]:
        raise ValueError(f"unknown workflow {name!r} in config/gainkart.yaml; choose one of: {', '.join(cfg['workflows'])}")
    flow = cfg["workflows"][name]
    s = Settings(
        root=root,
        profile=cfg["profile"],
        agent_name=cfg.get("agent_name", "Jugaadu Pehelwan"),
        steps=flow["steps"],
        workflow=name,
        ai=bool(flow.get("ai", True)),
        prompts=cfg["prompts"],
        matching=cfg.get("matching", {}),
        images=cfg.get("images", {}),
        playground=cfg.get("playground", {}),
        live=cfg.get("live", {}),
        backend=os.getenv("GAINKART_BACKEND", "glimmer"),
        llm_urls=[u.strip() for u in os.getenv("GAINKART_LLM_URLS", "").split(",") if u.strip()],
        llm_model=os.getenv("GAINKART_LLM_MODEL", "muse-glimmer"),
        llm_timeout_s=float(os.getenv("GAINKART_LLM_TIMEOUT_S", "180")),
        llm_max_tokens=int(os.getenv("GAINKART_LLM_MAX_TOKENS", "4096")),
        llm_api_key=os.getenv("GAINKART_LLM_API_KEY") or None,
    )
    for k, v in overrides.items():
        setattr(s, k, v)
    return s
