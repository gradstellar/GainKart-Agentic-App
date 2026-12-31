"""GainKart playground: the phone app (PWA) and its API. Start with `make playground`.

    GET  /                     the app
    GET  /api/config           profile, cards, passes, store fees, the step list
    POST /api/basket           {plan_text?} -> basket (step 1 of the scanned workflow)
    POST /api/runs             multipart -> NDJSON event stream
                               list workflow: list_text, apps (comma list)
                               scanned workflow: basket (JSON), sample (bool), files[]
    POST /api/toggles          {id, active} -> switch a card or pass on/off (data/toggles.json)
    GET  /api/runs             recent runs"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from gainkart.core.config import load_profile, load_settings
from gainkart.core.contracts import Basket
from gainkart.core.llm import make_backend
from gainkart.orchestrator import Orchestrator
from gainkart.orchestrator.run import TITLES as STEP_TITLES

WEB = Path(__file__).parent / "web"
S = load_settings()
BACKEND = make_backend(S) if S.ai else None
app = FastAPI(title="GainKart")
app.mount("/static", StaticFiles(directory=WEB), name="static")


def _orch() -> Orchestrator:
    return Orchestrator(S, load_profile(S.skill_dir, S.data_dir), BACKEND)   # re-read YAML each run


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(WEB / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js")
def sw():
    return FileResponse(WEB / "sw.js", media_type="text/javascript")


@app.get("/api/config")
def config():
    p = load_profile(S.skill_dir, S.data_dir)
    return {"agent": S.agent_name, "profile": p.me, "diet_plan": p.diet_plan, "cards": p.cards(),
            "passes": p.passes(), "stores": p.stores, "backend": S.backend if S.ai else "none",
            "workflow": S.workflow, "ai": S.ai,
            "live": {k: S.live.get(k) for k in ("apps", "default_apps", "app_notes", "reuse_min")},
            "model_hosts": [u.split("//")[-1].split("/")[0] for u in S.llm_urls],
            "steps": [{**s, "title": STEP_TITLES.get(s["name"], s["name"])} for s in S.steps]}


class BasketIn(BaseModel):
    plan_text: str | None = None


@app.post("/api/basket")
def basket(body: BasketIn):
    o = _orch()
    res = o.make_basket(o.new_context(plan_text=body.plan_text))
    from dataclasses import asdict
    return {"basket": asdict(res.output), "why": res.why, "used_model": res.used_model, "error": res.error,
            "ms": res.ms}


class ToggleIn(BaseModel):
    id: str
    active: bool


@app.post("/api/toggles")
def toggles(body: ToggleIn):
    load_profile(S.skill_dir, S.data_dir).set_toggle(body.id, body.active)
    return {"ok": True}


@app.post("/api/runs")
async def runs(basket: Annotated[str, Form()] = "", sample: Annotated[bool, Form()] = False,
               files: Annotated[list[UploadFile] | None, File()] = None,
               list_text: Annotated[str, Form()] = "", apps: Annotated[str, Form()] = ""):
    files = files or []
    images = [(f.filename or f"shot-{i}.png", await f.read()) for i, f in enumerate(files)]
    try:
        b = Basket.from_dict(json.loads(basket)) if basket.strip() else None
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise HTTPException(400, "The saved list is damaged. Make your list again.") from e
    o = _orch()
    ctx = o.new_context(images=images, basket=b, sample_carts=sample or not images,
                        list_text=list_text, apps=[a.strip() for a in apps.split(",") if a.strip()])

    def feed():
        for ev in o.stream(ctx):
            yield json.dumps(ev.to_dict(), ensure_ascii=False, default=str) + "\n"
    return StreamingResponse(feed(), media_type="application/x-ndjson")


@app.get("/api/runs")
def recent():
    d = S.data_dir / "runs"
    files = sorted(d.glob("*.json"), reverse=True)[:20] if d.exists() else []
    out = []
    for f in files:
        try:
            last = json.loads(f.read_text())[-1]["output"]
            w = next((a for a in last.get("apps", []) if a["app"] == last.get("winner")), None)
            out.append({"run_id": last["run_id"], "winner": w and w["label"], "total": w and w["total"],
                        "saved": last.get("saved_vs_worst")})
        except (ValueError, KeyError, IndexError):
            continue
    return JSONResponse(out)
