# 0001: Code does the money maths; the model reads and explains

- **Status:** accepted
- **Date:** 2026-11-27
- **Deciders:** R

## Context

The whole point is a ₹ answer people trust (and that holds up in a video). A model can misread or invent a number;
offer terms (caps, minimums, days) are rules, not judgement.

## Options

1. Let the model compare carts and pick: least code; numbers can be wrong and can't be explained.
2. Code computes every bill and the split; the model only reads unstructured input and writes the sentence.

## Decision

Option 2. The model is used for: diet plan → list, screenshot → lines, product matching, the verdict sentence.
Bills, offers, split and ranking are plain Python. The verdict is checked: any ₹ not in the facts → template.

## Consequences

Totals are reproducible and testable offline. Offer terms must be kept right in `offers.yaml`.
