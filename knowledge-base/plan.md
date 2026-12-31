# GainKart plan

**One line:** your diet plan in, the cheapest Blinkit / Zepto / Instamart cart out, after your card offers and
every fee, with the reason in plain words. The agent is **Jugaadu Pehelwan**.

**Who it's for:** one person (R) who goes to the gym, cares about daily protein (not bulking), orders groceries
every Sunday, and makes content out of the build.

**Rules it keeps**
- Code does the money maths. The model reads (plans, screenshots, product names) and explains. It never sets a ₹.
- Every step is visible on the phone with its own "why" (same idea as my other agent playground).
- ₹0 to run: own model host, open-source libraries, the phone app is a web app installed from the browser.
- Personal use: your own carts, once a week. No scraping in phase 1.

## Phases

Status: ✅ done · 🟡 in progress · ⬜ to do

### Phase 1: screenshot mode (30 Nov 2026) ✅

| ID | Task | Status |
|---|---|---|
| P1-01 | Repo in the standard agent layout: `skills/me`, `prompts/`, agents, orchestrator, fake backend, playground | ✅ |
| P1-02 | Basket agent: diet plan → weekly list with quantities, protein and Hindi aliases | ✅ |
| P1-03 | Cart reader agent: screenshots → items, prices, fees (vision; long screenshots cut into tiles) | ✅ |
| P1-04 | Matcher agent: cart lines → list items, with a quantity factor (200 g ×1 → ×2 for 400 g) | ✅ |
| P1-05 | Offers agent: fees, passes, best instant card offer, cashback as a note | ✅ |
| P1-06 | Optimiser agent: best single app, best 2-app split, split only above your ₹ rule | ✅ |
| P1-07 | Verdict agent: Hinglish verdict from Jugaadu Pehelwan, with a guard against invented ₹ | ✅ |
| P1-08 | Phone app: Basket, Pehelwan (live steps), Verdict, Offers; installable | ✅ |
| P1-09 | 18 offline tests; sample run equals the concept numbers (₹2,027 / ₹2,158 / ₹2,225) | ✅ |
| P1-10 | First live run on MuseGlimmer with real screenshots | ⬜ your-model-host didn't answer on 30 Nov |
| P1-11 | Your real diet plan, cards, pincode and app fees in `data/profiles/me/` (`make profile`) | ⬜ needs your input |

### Phase 2: live price agent 🟡

| ID | Task |
|---|---|
| P2-01 | Live search per app in a normal Chrome window with your saved location/login, slow, one at a time. ✅ Blinkit · 🟡 Zepto (login once) · ⛔ Instamart (403) |
| P2-02 | Search each basket item, pick the pack that fits the plan, read price and stock ✅ |
| P2-03 | The same steps after "fetch" are reused (offers → optimise → verdict), from a typed list, with no AI ✅ `ListParsingAgentWorkflow` |
| P2-04 | Offer terms read from the bank/app offer page into `offers.yaml` (with a human check) |

### Phase 3: phone polish ⬜

| ID | Task |
|---|---|
| P3-01 | Tailscale so the phone reaches the laptop from anywhere |
| P3-02 | Share a screenshot straight from the Blinkit/Zepto app into GainKart (Web Share Target) |
| P3-03 | Cartoon Jugaadu Pehelwan avatar and a short win animation for reels |

### Phase 4: autopilot ⬜

| ID | Task |
|---|---|
| P4-01 | Sunday 9 am run (cron) and a Telegram message with the verdict |
| P4-02 | SQLite price history and charts ("Zepto was cheapest 7 of 10 weeks") |
| P4-03 | "Total saved this year" counter |

## Open questions

- Are these model hosts allowed for this project? If not, switch `GAINKART_LLM_URLS` to a free
  backup (Gemini free tier, or Ollama on the laptop). See `decisions/0003-model-hosts.md`.
- Which cards do you actually hold, and their current offers?
