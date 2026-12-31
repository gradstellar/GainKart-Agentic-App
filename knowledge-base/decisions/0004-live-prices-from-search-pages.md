# 0004: Live prices from each app's own search page, no bot tricks

- **Status:** accepted
- **Date:** 2026-11-30
- **Deciders:** R

## Context

R wants live prices for a list of items from Blinkit, Zepto and Instamart, before discounts and cards are added.
None of the three has a public API. Probes on 30 Nov, with a normal Chrome window and no login:

| App | What happened |
|---|---|
| Blinkit | search page loads `/v1/layout/search` JSON with every product (`cart_item`: name, price, MRP, unit, inventory). Location comes from the `gr_1_lat` / `gr_1_lon` cookies. |
| Zepto | search page loads `bff-gateway.zepto.com/.../search` JSON (`productResponse`: price and MRP in paise, pack size, stock, Zepto Pass price). The first search works; the next ones ask for a login. Location is the one chosen in the site. |
| Instamart | HTTP 403 "We'll be back shortly" on every page, including the home page: Swiggy blocks automated browsers. |

## Options

1. Call the apps' internal APIs directly: fast; needs tokens and headers copied from the site, breaks often, and
   is plainly against their terms.
2. Open each app's search page in a normal Chrome window, with your own saved location and login, and read the
   JSON that page loads anyway; one search at a time with a pause.
3. Hide that the browser is automated to get past blocks: refused. It is bot-detection evasion, and the tooling
   blocked it on 30 Nov.

## Decision

Option 2. One persistent Chrome profile per app in `data/browser/<app>` (git-ignored). Blinkit's location is set
from `profile.yaml`; Zepto and Instamart use whatever R sets once with `gainkart live --setup`. A site that blocks
or asks for login stops being searched for that run and is reported, not retried. Instamart uses screenshot mode.

## Consequences

- About 8 s per item per app (page load + 1.5 s pause): 12 items ≈ 100 s per app.
- Product choice is code: every word of the item (or an alias) must be in the product name; flavoured / chocolate /
  dressing-style variants are skipped unless asked; cheapest cost for the plan quantity wins (2 × 200 g vs 400 g).
- When a site changes its JSON shape, its adapter in `src/gainkart/live/sites.py` needs an update.
