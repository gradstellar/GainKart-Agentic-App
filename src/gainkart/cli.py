"""gainkart playground | run --sample | run IMG... | hosts | init-profile"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from gainkart.core.config import load_profile, load_settings
from gainkart.core.config.profile import PRIVATE_FILES, private_dir
from gainkart.core.llm import make_backend
from gainkart.orchestrator import Orchestrator


def init_profile(s) -> None:
    """Copy the samples to the private folder. A file that is already there is never touched."""
    d = private_dir(s.skill_dir, s.data_dir)
    d.mkdir(parents=True, exist_ok=True)
    for name in PRIVATE_FILES:
        if (d / name).exists():
            print(f"kept     {d / name}")
        else:
            shutil.copyfile(s.skill_dir / name, d / name)
            print(f"created  {d / name}")
    print("Put your real details in these files. Git ignores them.")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="gainkart", description="Jugaadu Pehelwan finds your cheapest cart.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("playground", help="start the phone app (http://<laptop-ip>:8795)")
    r = sub.add_parser("run", help="run every step in the terminal")
    r.add_argument("images", nargs="*", help="cart screenshots")
    r.add_argument("--sample", action="store_true", help="use the sample carts instead of screenshots")
    r.add_argument("--fake", action="store_true", help="no model (every agent uses its fallback)")
    sub.add_parser("hosts", help="is the model host reachable?")
    sub.add_parser("init-profile", help="copy the sample profile to a private folder that git ignores")
    lv = sub.add_parser("live", help="live prices from Blinkit / Zepto / Instamart for a list of items")
    lv.add_argument("items", nargs="*", help='items as "name=qty", e.g. "paneer=400 g" (default: sample basket)')
    lv.add_argument("--apps", default="", help="comma list, e.g. blinkit,zepto")
    lv.add_argument("--setup", action="store_true", help="open each app once to set your location / log in")
    a = ap.parse_args(argv)

    s = load_settings()
    if a.cmd == "playground":
        import uvicorn
        print(f"GainKart: open http://<this laptop's Wi-Fi IP>:{s.playground.get('port', 8795)} on your phone")
        uvicorn.run("playground.app:app", host=s.playground.get("host", "0.0.0.0"),
                    port=int(s.playground.get("port", 8795)), app_dir=str(s.root))
        return
    if a.cmd == "init-profile":
        init_profile(s)
        return
    if a.cmd == "hosts":
        b = make_backend(load_settings(backend="glimmer"))
        for url, status in b.ping():
            print(f"{url:50} {status}")
        return
    if a.cmd == "live":
        from gainkart.live_cli import live
        live(s, a)
        return
    if getattr(a, "fake", False):
        s.backend = "fake"
    p = load_profile(s.skill_dir, s.data_dir)
    orch = Orchestrator(s, p, make_backend(s))
    images = [(Path(f).name, Path(f).read_bytes()) for f in a.images]
    ctx = orch.new_context(images=images, sample_carts=a.sample or not images)
    for ev in orch.stream(ctx):
        if ev.status == "running":
            print(f"\n▶ {ev.step}")
        elif ev.status != "finished":
            print(f"  [{ev.status}] {ev.ms} ms")
            for w in ev.why:
                print(f"   Pehelwan › {w}")
        else:
            o = ev.output
            print("\n=== verdict ===")
            for x in o["apps"]:
                tag = " (missing items)" if x["missing"] else ""
                print(f"  {x['label']:10} ₹{x['total']:>9,.2f}{tag}")
            print(f"\n  {o.get('verdict')}\n  run saved: data/runs/{o['run_id']}.json · {o['ms']} ms")


if __name__ == "__main__":
    main()
