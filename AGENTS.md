# AGENTS.md

Rules for anyone changing this repo, people and coding agents.

- **Code does the maths.** No ₹ amount may come from a model. Bills, offers, splits and rankings are code
  (`knowledge-base/decisions/0001`).
- **One agent, one step.** Agents don't call each other; the orchestrator passes results. A new step = an agent
  folder + an entry under its workflow in `config/gainkart.yaml` + a title in `orchestrator/run.py`.
- **No AI in `ListParsingAgentWorkflow`.** Its config says `ai: false`; no step in it may call a model.
- **Every agent has a fallback** for when the model is off. `GAINKART_BACKEND=fake` must run end to end.
- **Reasons** come from `skills/<profile>/reasons.yaml` only. Never type a "why" sentence in code.
- **Prompts:** no prompt text in Python. A change is a new `prompts/<name>_v<N>.md`, pinned in config.
- **Personal data:** screenshots and runs stay in `data/` (git-ignored). Real profile details go in
  `data/profiles/<profile>/`; `skills/<profile>/` is public and holds samples only. Never copy a real cart into `tests/`.
- **Docs:** a behaviour change adds a note in `knowledge-base/build-log/`. A choice between real options adds an
  ADR in `knowledge-base/decisions/`. Same commit as the code.
- Run `make check` before saying a change is done.
