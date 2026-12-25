# results-hybrid-10b.4 — STATUS: STOPPED (DATA-1 blocker)

Everything here is **pre-fix evidence**, NOT experimental results:

- `split_build.json` — dev / heldout-v2 build record (isolation proof, counts). Valid at
  file-identity level; the built audio is quarantined (corrupted loader, DATA-1).
- `explore-baseline.json` — baseline summary measured on corrupted dev before the blocker was
  found; retained only as evidence. NOT a result.
- `explore-features.json` — the feature profile whose implausible values (energy ~3.5e8,
  ZCR ~123-127 in all conditions) exposed the corruption.

No Hybrid candidate was designed, tuned, or evaluated. See
`docs/phase-10b.4-blocker-audio-corruption.md`.
