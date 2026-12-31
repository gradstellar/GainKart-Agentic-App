# 0006: Two workflows, picked in config; the typed list goes first

- **Status:** accepted
- **Date:** 2026-12-31
- **Deciders:** R

## Context

The scanned workflow needs the model host, which was down on 30 Nov and 31 Dec. R asked for something simpler first:
type a list, pick the apps, get the decision, no AI. The AI pipeline should be easy to turn on later.

## Options

1. Replace the scanned pipeline: simplest code; throws away working steps.
2. Two named workflows in config sharing the offers, optimise and verdict steps: one switch, one set of money rules.

## Decision

Option 2. `workflow-select` names the workflow; each has its own `steps` and an `ai` flag. With `ai: false` the agents
get no model backend at all.

## Consequences

- A fix to bills or splits helps both workflows.
- The typed list depends on the shops' search pages, so a site change can break an adapter (`decisions/0004`).
- Instamart returns HTTP 403 to automated browsers, so it needs the scanned workflow.
