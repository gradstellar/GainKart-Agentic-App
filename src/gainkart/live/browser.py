"""One persistent Chrome profile per app in data/browser/<app>: location and login you set once are kept."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path


@contextmanager
def chrome(profile_dir: Path, headless: bool = False):
    from playwright.sync_api import sync_playwright
    profile_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        args = [] if headless else ["--window-position=2400,0"]   # off-screen so it doesn't get in your way
        ctx = p.chromium.launch_persistent_context(str(profile_dir), channel="chrome", headless=headless,
                                                   viewport={"width": 1280, "height": 900}, locale="en-IN",
                                                   args=args)
        try:
            yield ctx
        finally:
            ctx.close()


def search_json(page, url: str, url_part: str | tuple[str, ...], wait_ms: int, seen_headers: dict | None = None):
    """Open a search page and collect the JSON responses whose URL contains `url_part`.
    `url_part` can be a tuple when a site uses more than one address (e.g. logged out vs logged in).
    Returns (bodies, document status, page text start). The matched request's headers go into `seen_headers`."""
    import json
    bodies: list[dict] = []
    parts = (url_part,) if isinstance(url_part, str) else url_part

    def on_resp(r):
        if any(p in r.url for p in parts) and "/filters" not in r.url:
            if seen_headers is not None and not seen_headers:
                seen_headers.update(r.request.headers)
            try:
                bodies.append(json.loads(r.text()))
            except Exception:  # noqa: BLE001, S110 - a half-loaded or non-JSON body is skipped
                pass
    page.on("response", on_resp)
    try:
        resp = page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(wait_ms)
        status = resp.status if resp else None
    finally:
        page.remove_listener("response", on_resp)
    try:
        text = " ".join(page.inner_text("body").split())[:300]
    except Exception:  # noqa: BLE001
        text = ""
    return bodies, status, text
