# 2026-12-31: typed list workflow (P2-03)

- New: My list screen, `list_parser` agent, `workflow-select`, `gainkart list`, "What to buy" on the verdict.
- Fixed in both workflows: one item no app has no longer hides the result; the 2-app split is now exact up to 12 shared
  items (it was the cheapest in 233 of 300 random carts); the verdict says when cards changed after it; a damaged saved
  list gives a clear 400 instead of a crash.

## How it was verified

- `make check`: ruff clean, 57 passed.
- Live, 31 Dec, five items on Blinkit and Zepto: all found in under a minute; a rerun with reused prices took 2.3 s.
- The first live run compared a 400 g loaf with an 800 g one and picked raw bananas, which made the wrong app win. Fixed by
  comparing the same pack size and skipping "raw" unless asked; both cases are tests.

## What is left

- Set the Zepto address (`gainkart live --setup --apps zepto`): it must match `profile.yaml` for a fair comparison.
- Product choice is by name and price only, so brand and quality can differ between apps.

## Update: Blinkit kept the old location (same day)

Blinkit's own saved spot (localStorage `location`) wins over the cookies set from `profile.yaml`, so a changed location was
ignored after the first run. The old spot is now removed before searching, and if the search still runs more than about
2 km from the profile's location, the app is left out (`wrong_location`).
