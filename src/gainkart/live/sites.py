"""Site adapters: the search URL, which JSON the page loads, and how to read products from it."""
from __future__ import annotations

from urllib.parse import quote_plus

from gainkart.live.base import LiveResult, Product
from gainkart.live.browser import search_json


def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


FAR = 0.02          # degrees, about 2 km: further than this is another delivery area


class Blinkit:
    app = "blinkit"
    want: tuple[float, float] | None = None

    def prepare(self, ctx, loc: dict) -> str:
        """Set the delivery spot from profile.yaml. Blinkit reads its cookies, but a spot it saved in localStorage on an
        earlier run wins over them, so an old one is removed first."""
        self.want = (float(loc["lat"]), float(loc["lon"]))
        ctx.add_init_script("""(() => { try {
            if (!location.hostname.endsWith("blinkit.com")) return;
            const c = JSON.parse(localStorage.getItem("location") || "null")?.coords;
            if (c && (Math.abs(c.lat - LAT) > 0.0005 || Math.abs(c.lon - LON) > 0.0005)) localStorage.removeItem("location");
        } catch {} })()""".replace("LAT", str(self.want[0])).replace("LON", str(self.want[1])))
        ctx.add_cookies([{"name": n, "value": str(v), "domain": "blinkit.com", "path": "/"}
                         for n, v in (("gr_1_lat", loc["lat"]), ("gr_1_lon", loc["lon"]),
                                      ("gr_1_locality", loc.get("label", "")))])
        return loc.get("label", f"{loc['lat']},{loc['lon']}")

    def search(self, page, query: str, wait_ms: int) -> LiveResult:
        hdr: dict = {}
        bodies, status, text = search_json(page, f"https://blinkit.com/s/?q={quote_plus(query)}",
                                           "/v1/layout/search", wait_ms, hdr)
        seen, out = set(), []
        for body in bodies:
            for d in _walk(body):
                ci = d.get("cart_item") if isinstance(d.get("cart_item"), dict) else None
                if not ci or "price" not in ci:
                    continue
                key = (ci.get("product_id"), ci.get("unit"))
                if key in seen:
                    continue
                seen.add(key)
                out.append(Product(self.app, ci.get("display_name") or ci.get("product_name", ""),
                                   ci.get("unit") or "", float(ci["price"]), _f(ci.get("mrp")),
                                   in_stock=(ci.get("inventory") or 0) > 0, brand=ci.get("brand")))
        res = _result(self.app, query, out, status, text)
        if hdr.get("lat"):
            res.location = f"searched at lat {hdr['lat']}, lon {hdr.get('lon')}"
            if self.want and _far(self.want, hdr):
                return LiveResult(self.app, query, [], "wrong_location",
                                  "Blinkit searched a different place from the one in your profile.", res.location)
        return res


# logged out, logged in
ZEPTO_SEARCH_APIS = ("search-federator-service/api/v1/search", "user-search-service/api/v3/search")


class Zepto:
    app = "zepto"

    def prepare(self, ctx, loc: dict) -> str:
        return "the location saved in Zepto's window (run `gainkart live --setup` to change it)"

    def search(self, page, query: str, wait_ms: int) -> LiveResult:
        bodies, status, text = search_json(page, f"https://www.zepto.com/search?query={quote_plus(query)}",
                                           ZEPTO_SEARCH_APIS, wait_ms)
        if not bodies and "login to continue" in text.lower():
            return LiveResult(self.app, query, [], "login_needed",
                              "Zepto wants a login after the first search. Run `gainkart live --setup` once.")
        seen, out = set(), []
        for body in bodies:
            for d in _walk(body):
                # logged out: {"productResponse": {...}}; logged in (v3): the same fields sit directly in the dict
                pr = d.get("productResponse") if isinstance(d.get("productResponse"), dict) else d
                if "discountedSellingPrice" not in pr or not isinstance(pr.get("product"), dict):
                    continue
                prod, var = pr.get("product") or {}, pr.get("productVariant") or {}
                key = var.get("id") or pr.get("id")
                if key in seen:
                    continue
                seen.add(key)
                extra = {"zepto_pass_price": pr["zeptoPassPrice"] / 100} if pr.get("zeptoPassPrice") else {}
                out.append(Product(self.app, prod.get("name", ""), var.get("formattedPacksize") or "",
                                   pr["discountedSellingPrice"] / 100, _f(pr.get("mrp"), 100),
                                   in_stock=not pr.get("outOfStock", False), brand=prod.get("brand"),
                                   extra=extra))
        return _result(self.app, query, out, status, text)


class Instamart:
    app = "instamart"

    def prepare(self, ctx, loc: dict) -> str:
        return "the location saved in Instamart's window"

    def search(self, page, query: str, wait_ms: int) -> LiveResult:
        _, status, text = search_json(
            page, f"https://www.swiggy.com/instamart/search?custom_back=true&query={quote_plus(query)}",
            "/api/instamart/search", wait_ms)
        if status == 403 or "be back shortly" in text.lower():
            return LiveResult(self.app, query, [], "blocked",
                              "Swiggy blocks automated browsers (HTTP 403). Use a cart screenshot for Instamart.")
        return LiveResult(self.app, query, [], "error", "Instamart parser not built yet: the page did load.")


SITES = {s.app: s for s in (Blinkit(), Zepto(), Instamart())}


def _far(want: tuple[float, float], hdr: dict) -> bool:
    lat, lon = _f(hdr.get("lat")), _f(hdr.get("lon"))
    return lat is None or lon is None or abs(lat - want[0]) > FAR or abs(lon - want[1]) > FAR


def _f(v, div: float = 1) -> float | None:
    try:
        return float(v) / div if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _result(app, query, products, status, text) -> LiveResult:
    if status and status >= 400:
        return LiveResult(app, query, [], "blocked", f"HTTP {status}")
    if not products:
        return LiveResult(app, query, [], "no_results", (text or "")[:120] or None)
    return LiveResult(app, query, products)
