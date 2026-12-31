# GainKart architecture

## Shape

One orchestrator, six agents, one step each. Agents never call each other: the orchestrator passes each result
to the next agent. The step list and its order live in `config/gainkart.yaml`; a step can be switched off there.

```mermaid
flowchart LR
  plan[Diet plan<br/>skills/me/diet_plan.md] --> A1
  shots[Cart screenshots<br/>from your phone] --> A2
  subgraph O[Orchestrator · src/gainkart/orchestrator/run.py]
    A1[1 Basket agent<br/>model] --> A2[2 Cart reader agent<br/>model, vision]
    A2 --> A3[3 Matcher agent<br/>model, name fallback]
    A3 --> A4[4 Offers agent<br/>code]
    A4 --> A5[5 Optimiser agent<br/>code]
    A5 --> A6[6 Verdict agent<br/>model, template fallback]
  end
  cfg[skills/me<br/>offers · stores · reasons] -.-> A4 & A5
  A6 --> phone[Phone app<br/>live steps + verdict]
  A6 --> runs[(data/runs/*.json)]
```

| # | Agent | Folder | Model? | In | Out | Fallback when the model is off |
|---|---|---|---|---|---|---|
| 1 | Basket | `agents/basket` | text | diet plan | `Basket` (items, qty, protein, aliases) | `basket.sample.yaml` |
| 2 | Cart reader | `agents/cart_reader` | vision | screenshots | `CartRead` per app (lines, item total, fees) | sample carts |
| 3 | Matcher | `agents/matcher` | text | basket + carts | `PriceTable` (app → item → ₹ for the plan qty) | rapidfuzz on names + aliases |
| 4 | Offers | `agents/offers` | no | price table | `Bill` per app | (code) |
| 5 | Optimiser | `agents/optimiser` | no | bills | `Plan` (ranking, winner, best split) | (code) |
| 6 | Verdict | `agents/verdict` | text | plan facts | Hinglish verdict | `reasons.yaml` template |

## The money rule

The model reads and writes words. Every ₹ comes from code:

- **Bill** (`agents/offers/calculator.py`): item total → handling fee → delivery fee (free above a limit) →
  small-cart fee → passes waive fees → best *instant* card offer (percent of item total, capped, minimum order,
  optional days). *Cashback* offers are a note, not counted. When the screenshot shows the fees for the full
  cart, the screenshot's fees win over `stores.yaml`.
- **Split** (`agents/optimiser/agent.py`): for every pair of apps, each item goes to the cheaper one, then items
  move one at a time while the two bills together get cheaper (fees and offer minimums make the greedy split
  wrong sometimes). A split is recommended only when it saves at least `split_min_saving` (₹75).
- **Verdict guard** (`agents/verdict/agent.py`): every ₹ in the model's sentence must be a number from the facts;
  otherwise the template sentence is used.

## Contracts

`src/gainkart/core/contracts/models.py`: `Basket`/`BasketItem`, `CartRead`/`CartLine`, `Bill`/`BillLine`,
`StepResult` (ok, output, why[], used_model, ms, error), `Event` (step, status, why[], output, ms), `RunContext`.

The orchestrator streams one `Event` per step: `running` → `done | failed | skipped`, then `finished` with the
summary the phone shows. The playground sends them as NDJSON lines; the phone reads the stream live.

## Config and personal pack

| File | Holds |
|---|---|
| `config/gainkart.yaml` | step list, prompt versions, image tiling, matching floor, playground port |
| `.env` | model hosts and model name (git-ignored) |
| `skills/me/profile.yaml` | pincode, protein target, apps, split rule |
| `skills/me/offers.yaml` | cards (offers with app, kind, percent, cap, min order, days) and passes |
| `skills/me/stores.yaml` | each app's fees |
| `skills/me/reasons.yaml` | every "why" sentence; code never types a reason |
| `prompts/*_v1.md` | the four prompts; a change is a new `_v2` file pinned in config |
| `data/profiles/me/` | your real copies of the profile, plan, basket, offers and stores files; each replaces its sample |
| `data/toggles.json` | card/pass on-off switches from the phone (YAML stays hand-edited) |

## Model hosts

MuseGlimmer (vLLM, OpenAI-style `/v1/chat/completions`, text + vision, temperature 0). Hosts are tried in order:
`your-model-host:8092` first, `your-fallback-host:8082` as fallback (a shared host; keep its load
light). A host that fails is skipped for 60 s. Both are private-network only, so the laptop runs the server on VPN
and the phone talks to the laptop. `GAINKART_BACKEND=fake` turns the model off; every agent then uses its
fallback. See `decisions/0003-model-hosts.md`.

## Phone app

`playground/app.py` (FastAPI) serves `playground/web/` (plain HTML/CSS/JS, installable as a PWA) on
`0.0.0.0:8795`. Four tabs: **Basket** (protein ring, list, edit plan), **Pehelwan** (upload screenshots, live
steps, the agent's line), **Verdict** (winner, bars to scale, why, bill, split), **Offers** (card/pass switches,
fees, history). API: `GET /api/config`, `POST /api/basket`, `POST /api/runs` (stream), `POST /api/toggles`,
`GET /api/runs`.

## Tests

`make check` = ruff + 18 offline tests (fake backend, sample carts, temp data folder): bill maths, caps,
minimums, days, passes, screenshot fees, JSON parsing, the verdict guard, alias matching, the full run equal to the
concept numbers, split recommendation, scripted model answers.
