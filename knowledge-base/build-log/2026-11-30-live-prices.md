# Live prices for a list of items (Blinkit live, Zepto after login, Instamart blocked)

`gainkart live` searches each app for every item and prints the cheapest product that covers the plan quantity.

## What changed

- `src/gainkart/live/`: site adapters (`sites.py`), pack-size parser (`units.py`), Chrome profile helper.
- `src/gainkart/agents/live_prices/`: picks the product per item and app (`pick`).
- `gainkart live [items "name=qty"] [--apps ...] [--setup]`; results saved to `data/live/<time>.json`.
- `config/gainkart.yaml: live` (apps, pause, wait, avoid words); `profile.yaml: location`.
- ADR `decisions/0004-live-prices-from-search-pages.md`.

## Why

Phase 2 (P2-01, P2-02), asked by R on 30 Nov: "first make this minimal flow: live prices".

## How it was verified

- `make check`: ruff clean, 23 passed (5 new tests for units and product picking).
- Live, 30 Nov, sample list of 12 items, Blinkit: searched at lat 18.591, lon 73.739 (Hinjewadi); 12/12 found;
  shelf total ₹2,531 in 97 s.
- First run picked wrong products (chicken gizzard for chicken breast, a salad dressing for spinach, strawberry
  yogurt, soyabean). Fixed by requiring every word of the item or an alias, plus avoid words.
- Zepto: paneer found (₹89 / 200 g); the second search asked for login → reported as `login_needed`.
- Instamart: HTTP 403 → reported as `blocked`.

## What is left

- R logs in to Zepto once: `uv run gainkart live --setup --apps zepto`.
- Feed live prices into match → offers → optimise → verdict (then fees and cards apply).
- Live prices on the phone (Pehelwan tab).

## Update: Zepto after login (same day)

- After the one-time login, Zepto's search page reads from `user-search-service/api/v3/search` instead of
  `search-federator-service/api/v1/search`. Product fields are the same but sit directly in the item, not under
  `productResponse`. The reader now accepts both (`ZEPTO_SEARCH_APIS` in `live/sites.py`).
- The alias "chicken boneless" let chicken thigh match "chicken breast". Changed it to "breast fillet".
- Result (12 sample items, shelf price): Blinkit ₹2,552, Zepto ₹2,358 (with chicken breast at ₹567). Both 12/12.
- Zepto's saved address is the one set in its window, not `profile.yaml`; it must match Blinkit's for a fair compare.
