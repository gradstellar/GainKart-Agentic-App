# 2026-12-31: cartoon theme, logo and mascot

- Logo and mascot are one drawing: Jugaadu Pehelwan as a shopping cart with a moustache, flexing arms and a rupee belt
  (`playground/web/mascot.js`, `icon.svg`, PNG icons for phones).
- Moods are CSS classes on `.mascot`: idle, `run`, `gulp`, `champ`, `sad`.
- The race moves with real search progress: a lane advances one step per finished item, and an app that says no falls over.
  Progress events now carry `app` and `item_status`.
- Jokes live in `JOKES` in `app.js`. Reasons ("why" sentences) still come only from `reasons.yaml`.
- All motion is off when the phone asks for reduced motion.
- `design/screens/` still shows the old dark theme.
