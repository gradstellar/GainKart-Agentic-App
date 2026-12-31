# Phase 1 built: screenshot mode, six agents, phone app

GainKart runs end to end: plan → list → screenshots → match → offers → split → Hinglish verdict, live on the phone.

## What changed

- Repo in the standard agent layout at `Agents-Innovation/GainKart` (P1-01).
- Six agents in `src/gainkart/agents/`, the orchestrator in `src/gainkart/orchestrator/run.py` (P1-02..07).
- Personal pack `skills/me/` (profile, sample plan, sample basket with aliases, cards, fees, reasons, sample carts).
- Prompts `prompts/{basket,cart_read,match,verdict}_v1.md`.
- Phone app `playground/` (P1-08), CLI `gainkart run|playground|hosts`.
- Model hosts: your-model-host first, your-fallback-host fallback (`decisions/0003`).

## Why

Phase 1 of `plan.md`.

## How it was verified

- `make check`: ruff clean, **18 passed**.
- `gainkart run --sample --fake`: Zepto ₹2,027, Instamart ₹2,158, Blinkit ₹2,225; saves ₹198; best split Blinkit +
  Zepto ₹2,015 saves ₹12, under the ₹75 rule, skipped. Same numbers as the concept page.
- Screens captured from the running app at 390 px (Playwright): `design/screens/`.
- Found and fixed while testing: name matching missed "Banana Robusta" and "Amul Masti Dahi" → aliases added;
  all screens showed at once (`display:flex` beat `hidden`) → `[hidden]` rule; the concept's ₹4.6 per 10 g
  protein was wrong → real value ₹23.7.

## What is left

- P1-10: first live run. your-model-host:8092 timed out on 30 Nov; not tried on your-fallback-host (the shared host) without R's ok.
- P1-11: R's real plan, cards, pincode, fees.

## Links

- Tech design page (architecture, run sequence, screenshots, money maths, status):
  https://claude.ai/artifact/24c3zjqeM4QevBa2UQw9Bt
