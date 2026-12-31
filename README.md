# GainKart

Your diet plan in, the cheapest Blinkit / Zepto / Instamart cart out, after your card offers and every fee.
The agent is **Jugaadu Pehelwan**: six small steps, each one visible on your phone with its reason.

```bash
make install
make profile                            # your private copy of the samples, in data/profiles/me/
GAINKART_BACKEND=fake make sample      # whole run on sample carts, no model
make playground                         # phone app on http://<laptop-ip>:8795
make check                              # lint + offline tests
```

| Folder | What |
|---|---|
| `src/gainkart/agents/` | basket, cart_reader, matcher, offers, optimiser, verdict |
| `src/gainkart/orchestrator/` | runs the steps from `config/gainkart.yaml`, streams events |
| `skills/me/` | **sample** profile, diet plan, cards, app fees; reason sentences, sample carts |
| `data/profiles/me/` | your **real** details, made by `make profile`; git ignores it |
| `prompts/` | versioned prompts |
| `playground/` | FastAPI server + the phone app |
| `knowledge-base/` | plan, architecture, decisions, build log, runbooks, screenshots |

This repo is public: never put real details in `skills/me/`. Edit the copies in `data/profiles/me/` instead.

Start with `knowledge-base/plan.md`.
