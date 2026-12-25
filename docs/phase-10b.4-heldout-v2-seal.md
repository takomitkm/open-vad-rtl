# Phase 10B.4 — heldout-v2 Seal Record

> **STATUS: SEALED + QUARANTINED (2026-12-25) — see `docs/phase-10b.4-blocker-audio-corruption.md`.**
> The dataset was built by the same buggy audio loader as every corpus since Phase 5; its `.npy`
> audio is distorted. It was never evaluated (seal intact) but must be REBUILT with the fixed
> loader (new version id) before any future acceptance run. Until then this seal covers a
> quarantined artefact; no metrics have been read from it.

Dataset: `~/workspace/_openvad_mig/datasets/prepared-holdout-v2`
Version: `openvad-hybrid-heldout-v2-v1`
Status: **SEALED** (2026-12-25, before any Hybrid design/tuning; no detector has been run on it).

## Sealed artefact identity

- `manifest.jsonl` SHA-256: `bff9c11bbbb240291afec7db8240652ac2530c4011211eaa49d5e493fb49754e`
- `manifest.sha256`: same value
- `dataset_version.json`: builder `analysis/datasets/build_hybrid_splits.py`
  (SHA `804567dbe14936797be6f070159f6d9396abd4e6e15ebce57639f4d143250787`),
  recipe parent `prepare_corpus_v2.py` (SHA `0edc571f…`), salt `open-vad-rtl-phase10b.4`
- `SEALED.json` present in the dataset directory with the rules below.

## Seal rules (binding for Phase 10B.4)

1. DO NOT run Baseline, Advanced or Hybrid evaluation on this dataset in Phase 10B.4.
2. DO NOT derive any performance metric from it or read its contents for tuning.
3. DO NOT copy its files or labels into dev.
4. Unseal ONLY after algorithm, parameters and protocol are all frozen AND the user authorizes
   final acceptance.

## Checks performed after building (integrity only — no evaluation)

- Builder output: entries = 919 (clean 80, music-only 100, noise-only 99, mixed 640);
  speakers 10; isolation intersections all 0 (speaker/utterance/stem vs dev, history, ho-v1).
- `manifest.sha256` matches `dataset_version.json.manifest_sha256`.
- No detector code path has opened any `prepared-holdout-v2` file.

Seal verification command (future):

    sha256sum -c ~/workspace/_openvad_mig/datasets/prepared-holdout-v2/manifest.sha256
    test -f ~/workspace/_openvad_mig/datasets/prepared-holdout-v2/SEALED.json
