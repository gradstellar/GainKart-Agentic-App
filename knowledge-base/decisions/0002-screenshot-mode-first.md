# 0002: Screenshot mode first, a live price bot later

- **Status:** accepted
- **Date:** 2026-11-27
- **Deciders:** R

## Context

Blinkit, Zepto and Instamart have no public price API, and their terms don't allow automated scraping. Prices
also depend on pincode and time.

## Options

1. Playwright bots with your own login from day one: fully automatic; against the apps' terms, breaks when the
   sites change, and is risky to show publicly.
2. You build the cart in each app and share screenshots; a vision model reads them: one minute of your time,
   always your real prices and fees, safe to show in videos.

## Decision

Option 2 for phase 1. Phase 2 adds a slow, once-a-week bot on your own account for personal use, behind the same
steps (fetch → match → offers → optimise → verdict).

## Consequences

The cart reader must handle long scrolling screenshots (tiles) and several screenshots per app (merge).
