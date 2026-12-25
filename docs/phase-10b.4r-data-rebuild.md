# Phase 10B.4R — Corpus Rebuild (corrected audio ingestion)

Date: 2026-12-25 · base commit `d60270c` · branch `cloud/eda-bootstrap`.
Loader: `analysis/datasets/audio_io.py` (version `pcm16-direct-v1`, SHA
`3369215e8b573d5ecd0b9577bb541b775ca476fbaf86544a63c6699195338db6`).
Builder: `analysis/datasets/rebuild_corpora_v3.py` (SHA
`9aca98f165a1e3bb8e859fe00559e3e0a01d5b8a355e076511162a90c7684f6f`).

## 1. What was rebuilt (all NEW directories; legacy untouched)

| New dir | dataset_version | entries | composition | speakers | total s | manifest SHA-256 |
|---|---|---:|---|---:|---:|---|
| `prepared-v3` | openvad-v3-historical-v1 | 1120 | clean 80 / music-only 200 / noise-only 200 / mixed 640 (same objects as v1/v2) | 20 | 63,173.8 | `34e0f7c3335f7405a2bba4bf41682d2c0b82bce2a29d8a82cdf417dddbd29cd6` |
| `prepared-v3-dev` | openvad-v3-dev-v1 | 919 | clean 80 / music-only 100 / noise-only 99 / mixed 640 | 10 | 33,068.7 | `e6a768096d3256ec382d00929fafefe59b623d6aae8e65700a579c5308ba5b9b` |
| `prepared-v3-heldout-v1` | openvad-v3-heldout-v1 | 919 | clean 80 / music-only 100 / noise-only 99 / mixed 640 | 20 | 36,723.5 | `f2e040b98c7bdbf02f91ec95e3a951d0d1a5f29dc93ded2a645dddb61f2e1d3f` |
| `prepared-v3-heldout-v2` (SEALED) | openvad-v3-heldout-v2-v1 | 919 | clean 80 / music-only 100 / noise-only 99 / mixed 640 | 10 | 32,457.0 | `25e6dd39fd612f4c3e07ee0a672133c0bb1a3022a3174c7ac78609ed803148e6` |

Correspondence to legacy corpora (all legacy dirs remain on disk, QUARANTINED, unmodified):
`prepared`/`prepared-v2` → `prepared-v3`; `prepared-final` → `prepared-v3-heldout-v1`;
`prepared-hybrid-dev` → `prepared-v3-dev`; `prepared-holdout-v2` → `prepared-v3-heldout-v2`.
`prepared-v3` uses the v2 GT recipe (v1's absolute-floor scheme was already superseded by
EVAL-2; the audio objects are the same).

Every rebuilt manifest was checked against the legacy manifest for that role:
**object sets identical** (conditions + ids), and for every mixed entry the random pool pick
(`noise_source`) and offset (`noise_start`) also identical — **0 mismatches in all four corpora**.
So the rebuild is the same dataset objects, re-decoded correctly.

## 2. Per-entry provenance (spec §3.1)

Each manifest entry now carries `provenance`: `source_file` (relative to datasets root),
`source_sha256`, `source_subtype`, `sample_rate`, `channels`, `output_dtype` (`int16`),
`loader_version`; mixed entries also carry `noise_source_provenance` for the background stem.
Each `dataset_version.json` records: dataset_version, builder + SHA, loader version + SHA,
recipe, `resampler: none (all sources native 16 kHz PCM_16 mono)`, output dtype int16,
GT constants, speakers, counts, manifest sha, sealed flag. Legacy raw archives untouched
(dev-clean.tar.gz md5 42e2234b…, musan.tar.gz r--r--r-- 11,086,114,085 B).

No new dataset, no license change, no resampling, no reuse of old corrupted npy.

## 3. Audio correctness spot-check (see loader validation + GT audit)

Corrected corpora now show true levels: e.g. clean `1272-128104-0000` RMS 2032 (true source
2029.6; old corrupted value 17148.8), music `music-fma-0000` RMS 6256.4, noise `noise-free-sound-0000`
RMS 10298.7 — equal to the `sf.read(dtype="int16")` source values. Full per-file SHA-256
integrity of all rebuilt `.npy` was verified by the audit (0 violations).

## 4. Legacy evidence status

Legacy corpora (`prepared`, `prepared-v2`, `prepared-final`, `prepared-hybrid-dev`,
`prepared-holdout-v2`) and all results derived from them (`results/`, `results-full/`,
`results-audit/`, `results-v2/`, `results-final/`, `results-hybrid-10b.4/` pre-fix files) are
**INVALIDATED_FOR_AUDIO-DRIVEN_PERFORMANCE_EVIDENCE** (DATA-1). They are kept read-only as
historical record and are never tabulated with the v3 results. Source-identity isolation audits
from earlier phases remain valid (they were identity-level, not sample-level).

## 5. Rebuild verification commands

    tools/venv/bin/python analysis/datasets/rebuild_corpora_v3.py   # refuses to overwrite; rebuilds all 4 (skips existing)
    tools/venv/bin/python analysis/datasets/audit_v3_corpora.py <corpus> [--out json]
    bash analysis/datasets/run_v3_audits.sh

Rebuild log: `analysis/datasets/rebuild_v3.log` (object-set checks all true).
Audits: `analysis/benchmark/results-10b4r/audit-*.json` (all PASS).
