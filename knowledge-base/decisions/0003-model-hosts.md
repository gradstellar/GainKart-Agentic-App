# 0003: MuseGlimmer on your-model-host first, your-fallback-host as fallback

- **Status:** accepted
- **Date:** 2026-11-30
- **Deciders:** R

## Context

GainKart needs text and vision. MuseGlimmer runs on private hosts: your-fallback-host:8082 (a shared host) and
your-model-host:8092. On 30 Nov R asked to use the your-model-host instance. Both hosts are private-network only.

## Options

1. your-fallback-host only: known good for vision; takes capacity from other work.
2. your-model-host first, your-fallback-host as fallback: keeps the shared host free most of the time.
3. A free public model (Gemini free tier, Ollama): works off VPN; sends your cart screenshots outside.

## Decision

Option 2, as an ordered list in `GAINKART_LLM_URLS`. A failing host is skipped for 60 s. `GAINKART_BACKEND=fake`
runs with no model at all.

## Consequences

- The laptop must be on VPN; the phone talks to the laptop, never to the hosts.
- your-model-host:8092 did not answer on 30 Nov (connect timeout), so the first live run is still open (P1-10).
- Check that this project may use these hosts; option 3 is one line in `.env` if not.
