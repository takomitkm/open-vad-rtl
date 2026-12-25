# Phase 10B.4R — Final heldout seal record (`prepared-v3-heldout-v2`)

Dataset: `~/workspace/_openvad_mig/datasets/prepared-v3-heldout-v2`
Version: `openvad-v3-heldout-v2-v1` — status **SEALED** (2026-12-25).

## Identity

- `manifest.jsonl` SHA-256: `25e6dd39fd612f4c3e07ee0a672133c0bb1a3022a3174c7ac78609ed803148e6`
- entries: 919 (clean 80, music-only 100, noise-only 99, mixed 640), 10 speakers,
  total 32,457.0 s
- loader: `analysis/datasets/audio_io.py` `pcm16-direct-v1`
  SHA `3369215e8b573d5ecd0b9577bb541b775ca476fbaf86544a63c6699195338db6`
- builder: `analysis/datasets/rebuild_corpora_v3.py`
  SHA `9aca98f165a1e3bb8e859fe00559e3e0a01d5b8a355e076511162a90c7684f6f`
- `SEALED.json` present in the dataset dir (same hash + rules).

## Isolation (rebuilt corpora, identity-level)

| intersection | count |
|---|---:|
| dev (v3-dev) ↔ heldout-v2 speakers / utterances / stems | **0 / 0 / 0** |
| heldout-v2 ↔ historical v3 (exposed) speakers / utterances / stems | **0 / 0 / 0** |
| dev ↔ historical v3 | **0 / 0 / 0** |
| dev / heldout-v2 ↔ heldout-v1 utterances / stems | **0 / 0** each |
| dev / heldout-v2 ↔ heldout-v1 speakers | 10 each — documented boundary condition (same 20-speaker pool was already partially consumed by the old, invalidated heldout-v1) |

Object-set check against the legacy manifest (same ids, same mixed `noise_source`/`noise_start`):
919 entries, 0 mismatches. Full per-file `.npy` SHA-256 integrity: 0 violations (audit).

## Seal rules (binding)

1. No Baseline / Advanced / Hybrid evaluation on this dataset in Phase 10B.4R.
2. No performance metric may be derived from it.
3. No content copy into dev; no tuning on it.
4. Unseal only after algorithm + parameters + protocol are all frozen AND the user authorizes
   final acceptance.

## Post-seal activity disclosure

After the seal, the only processing applied was the Phase 10B.4R §4 integrity + GT-distribution
audit required for every rebuilt corpus (`audit-prepared-v3-heldout-v2.json`): SHA-256 / length /
lead-tail-zero / label-distribution / cross-SNR-GT-consistency checks. **No detector was run and
no performance metric was computed.** No result from this dataset exists in this phase.

## Known limitations of this heldout pool (from the 10B.4 split design)

- music stems come only from the jamendo/rfm collections (the fma etc. families were consumed by
  earlier corpora);
- speaker identities overlap the already-invalidated heldout-v1 (the only remaining 20 speakers
  are those; the v1 results were computed on corrupted audio and are void), dev and heldout-v2
  speakers are disjoint.
