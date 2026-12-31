<img src="playground/web/icon-192.png" width="96" alt="GainKart logo: a shopping cart with a wrestler's moustache, flexing arms and a rupee belt">

# GainKart

Type your shopping list, pick the apps, and get the cheapest order after your card offers and fees.
The agent is **Jugaadu Pehelwan**: small steps, each one visible on your phone with its reason.

`workflow-select` in `config/gainkart.yaml` picks the workflow. Restart the app after changing it.

| Workflow | What you give it | AI |
|---|---|---|
| `ListParsingAgentWorkflow` (on now) | a typed list; it checks live prices on Blinkit and Zepto | none |
| `ScannedList-Intelligent-AgentWorkflow` | a diet plan and cart screenshots | MuseGlimmer |

Instamart blocks automatic price checks, so it only works with screenshots.

```bash
make install
make profile                            # your private copy of the samples, in data/profiles/me/
GAINKART_BACKEND=fake make sample      # whole run on sample carts, no model
make playground                         # phone app on http://<laptop-ip>:8795
uv run gainkart list "paneer 400 g" "30 eggs"             # typed list, in the terminal
uv run gainkart live --setup --apps zepto                 # once: set your Zepto address and login
make check                              # lint + offline tests
```

| Folder | What |
|---|---|
| `src/gainkart/agents/` | list_parser, live_prices, basket, cart_reader, matcher, offers, optimiser, verdict |
| `src/gainkart/orchestrator/` | runs the steps from `config/gainkart.yaml`, streams events |
| `skills/me/` | **sample** profile, diet plan, cards, app fees; reason sentences, sample carts |
| `data/profiles/me/` | your **real** details, made by `make profile`; git ignores it |
| `prompts/` | versioned prompts |
| `playground/` | FastAPI server + the phone app |
| `knowledge-base/` | plan, architecture, decisions, build log, runbooks, screenshots |

This repo is public: never put real details in `skills/me/`. Edit the copies in `data/profiles/me/` instead.

Start with `knowledge-base/plan.md`.
