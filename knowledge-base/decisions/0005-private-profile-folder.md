# 0005: Real profile details live in data/profiles, not skills

- **Status:** accepted
- **Date:** 2026-12-31
- **Deciders:** R

## Context

The repo is public. `skills/me/` is tracked by git and its README asked for your real diet plan, cards and location,
so the next commit could have published them.

## Options

1. Git-ignore `skills/me/`: a fresh clone then has no samples, and the tests need them.
2. A private folder whose files replace the samples: one extra lookup; samples and tests stay as they are.

## Decision

Option 2, in `data/profiles/<profile>/`, because `data/` is already git-ignored. `make profile` creates the copies and
never overwrites one. Files are replaced whole, not merged, so a sample card can't mix with your real ones.

## Consequences

- A new setting added to a sample file must be added to your private copy by hand.
- Private files exist only on this laptop. Git does not back them up.
