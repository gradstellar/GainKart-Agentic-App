# GainKart

Your diet plan in, the cheapest Blinkit / Zepto / Instamart cart out, after your card offers and every fee.
The agent is **Jugaadu Pehelwan**: six small steps, each one visible on your phone with its reason.

```bash
make install
GAINKART_BACKEND=fake make sample      # whole run on sample carts, no model
make playground                         # phone app on http://<laptop-ip>:8795
make check                              # lint + 18 offline tests
```

| Folder | What |
|---|---|
| `src/gainkart/agents/` | basket, cart_reader, matcher, offers, optimiser, verdict |
| `src/gainkart/orchestrator/` | runs the steps from `config/gainkart.yaml`, streams events |
| `skills/me/` | your profile, diet plan, cards, app fees, reason sentences, sample carts |
| `prompts/` | versioned prompts |
| `playground/` | FastAPI server + the phone app |
| `knowledge-base/` | plan, architecture, decisions, build log, runbooks, screenshots |

Start with `knowledge-base/plan.md`.
