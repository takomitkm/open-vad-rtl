# Phase 10B.4 — Data Split Design & Isolation Audit

> **STATUS: QUARANTINED (2026-12-25) — see `docs/phase-10b.4-blocker-audio-corruption.md`.**
> The splits were built by `build_hybrid_splits.py`, which imports the same buggy
> `load_mono16k` (`/256` on left-aligned int32 PCM_16) used by every corpus since Phase 5;
> the stored `.npy` audio is distorted (`int16((sample*256) mod 65536)`). The **split definition,
> isolation proof, speaker/stem assignment and seeds remain valid at file-identity level** and can
> be rebuilt after fixing the loader, but the built corpora `prepared-hybrid-dev/` and
> `prepared-holdout-v2/` must NOT be used for evaluation until rebuilt with a new version id.
> No Hybrid design/tuning/evaluation was performed after this discovery.

Date: 2026-12-25 · base commit `c4cced0` · branch `cloud/eda-bootstrap`.

## 1. Remaining fresh pool — audit recomputed from disk

The Phase 10B.3 decision doc quoted "2,623 unused LibriSpeech flac (20 speakers)" — **that count
was pre-speaker-isolation** (2,703 total − 80 used in v1/v2). Corrected audit for 10B.4:

| Pool | Remaining after v1+v2+heldout-v1 |
|---|---|
| LibriSpeech dev-clean flac **on the 20 still-usable speakers** | **1,314** |
| MUSAN music stems | **360** (jamendo 213, rfm 147 — the other sources were consumed by v1/v2/ho-v1) |
| MUSAN noise stems | **631** |

Why 1,314 not 2,623: the other 1,309 unused flac belong to speakers already exposed in Phase
5/6/10B.2 (dev tuning + test), so using them would violate speaker-level isolation. They are
excluded. No new dataset was introduced; no historical test or heldout-v1 utterance was reused.

Limitation recorded: the remaining music stems are only from the jamendo/rfm collections (the
fma/hd-classical/fma-western-art families were consumed earlier). Gates therefore compare Hybrid
vs Baseline **on the same dev data**; cross-family generalisation is an assumption, not a claim.

## 2. Split rule (`analysis/datasets/build_hybrid_splits.py`, SHA 804567db…)

SALT `open-vad-rtl-phase10b.4`; deterministic hash ordering (sha256 of SALT+tag+id):

- Speakers (20 → 10/10, key `:spk:`):
  - **dev**: 84, 777, 5338, 5694, 6295, 6313, 6319, 6345, 8297, 8842
  - **heldout-v2**: 422, 652, 3576, 3752, 3853, 5536, 5895, 6241, 7850, 7976
- Utterances: per speaker, first 8 remaining flac in sorted chapter/file order (skipping every
  utt id used by v1/v2/ho-v1) → 80 clean per split.
- Music stems: sha256 `:music:` order, first 100 dev, next 100 heldout-v2.
- Noise stems: sha256 `:noise:` order, first 100 dev, next 100 heldout-v2.
- Both splits use the identical v2 recipe: clean (derived labels), music-only / noise-only
  (all-zero), mixed 80 × {noise,music} × {20,10,5,0} dB with constructive 2 s lead/tail.
  Mix RNG seed = `stable_hash(id + "_<split>_<category>_<snr>")` → dev and ho-v2 differ.

## 3. Actual manifests

| | dev (`prepared-hybrid-dev`) | heldout-v2 (`prepared-holdout-v2`) |
|---|---|---|
| dataset_version | openvad-hybrid-dev-v1 | openvad-hybrid-heldout-v2-v1 |
| entries | 919 | 919 |
| clean / music-only / noise-only / mixed | 80 / 100 / 99 / 640 | 80 / 100 / 99 / 640 |
| total seconds | 33,068.7 (9.19 h) | 32,457.0 (9.02 h) |
| manifest.jsonl SHA-256 | 7cb5c51c…e3742 | bff9c11b…754e |
| builder SHA-256 | 804567db… | 804567db… |
| recipe parent SHA-256 | 0edc571f… (prepare_corpus_v2.py) | same |
| clean speech_frac p10/p50/p90 | 0.888 / 1.000 / 1.000 | 0.855 / 1.000 / 1.000 |

Per-file SHA-256 for every entry is inside each manifest; `manifest.sha256` pins the manifest.

## 4. Isolation proof (computed on the built manifests, printed by builder)

| Intersection | count |
|---|---|
| dev ↔ heldout-v2 speakers | **0** |
| dev ↔ heldout-v2 utterances | **0** |
| dev ↔ heldout-v2 stems | **0** |
| dev/ho-v2 ↔ history (v1+v2) speakers / utterances / stems | **0 / 0 / 0** each |
| dev/ho-v2 ↔ heldout-v1 utterances / stems | **0 / 0** each |
| dev/ho-v2 ↔ heldout-v1 speakers | 10 each — **documented boundary condition** |

Speaker overlap with heldout-v1: heldout-v1 already consumed 4 utterances on each of the same 20
"fresh" speakers (the only speakers never exposed to Phase 5/6 tuning). Within the mandated pool
there are no other speakers. dev and heldout-v2 are fully speaker-disjoint from each other and
from all prior benchmarks; only the consumed ho-v1 shares those speaker identities. No ho-v1
result (aggregate or per-recording) is used for design/tuning; ho-v1 is inert evidence.

## 5. Verdict

Dual isolation (dev vs heldout-v2, and both vs all historical tuning/test data) is **credible at
speaker, utterance and stem level**, with enough data: dev 919 files / 9.19 h, heldout-v2 919
files / 9.02 h, all condition cells present. Proceed. heldout-v2 is sealed (see seal doc).
