"""Live prices from the apps' own search pages, in a normal Chrome window with your saved location.

Each site adapter opens its search page for an item and reads the JSON the page itself loads (no private API
calls, no bot tricks). If a site blocks the browser, the adapter says so and that app falls back to screenshots."""
from gainkart.live.base import LiveResult, Product
from gainkart.live.units import Qty, parse_qty

__all__ = ["LiveResult", "Product", "Qty", "parse_qty"]
