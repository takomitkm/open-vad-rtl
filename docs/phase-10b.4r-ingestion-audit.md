# Phase 10B.4R — Audio Ingestion Chain Audit

Date: 2026-12-25 · base commit `d60270c` · branch `cloud/eda-bootstrap`.
Purpose: enumerate EVERY audio read / conversion path before fixing anything, per spec §1.

## 1. Format inventory (all raw sources on disk, scanned with soundfile.info)

| Pool | Files | subtype / rate / channels | errors |
|---|---:|---|---:|
| LibriSpeech dev-clean `*.flac` | 2,703 | PCM_16 / 16000 / mono (100%) | 0 |
| MUSAN music `musan/music/**/*.wav` | 660 | PCM_16 / 16000 / mono (100%) | 0 |
| MUSAN noise `musan-noise-extract/musan/noise/**/*.wav` | 930 | PCM_16 / 16000 / mono (100%) | 0 |
| MUSAN speech (never extracted; only in archive) | 0 | — | — |

No PCM_24, PCM_32, FLOAT, stereo or non-16 kHz inputs exist in the repository's data. The new
loader therefore accepts ONLY PCM_16 / 16 kHz / mono and raises a typed error for anything else
(no silent conversion). No resampler is used anywhere in the pipeline (all sources native 16 kHz);
the only resampling code in the tree is `analysis/benchmark/samp_experiment.py` (an 8 kHz research
experiment, opt-in, unrelated to corpus building).

## 2. Call graph

```
source flac/wav (PCM_16, 16kHz, mono)
   │  libsndfile via soundfile (sf.read)
   ▼
decode → int16 sample array  ──► derive_activity() / ground-truth construction
   │                                   │
   ▼                                   ▼
write .npy (corpus audio)        write <file>.gt.npy (uint8 labels)
   │                                   │
   ▼                                   ▼
np.load / np.frombuffer in evaluation scripts → detector (RTL-model / candidate / WebRTC) → metrics
```

All audio enters the pipeline ONLY at corpus-build time. No evaluation or model script reads
flac/wav directly; they all consume the stored `.npy` + `.gt.npy` (or `np.load` in tests). So the
single corrupt step was the corpus-build loader; fixing it and rebuilding the `.npy` corpora is
sufficient (verified by the grep inventory below).

## 3. Every audio read / scale / cast site (repository-wide grep)

Searched: `load_mono16k`, `sf.read`, `soundfile`, `dtype="int32"`, `dtype="int16"`, `/256`,
`/65536`, `astype(np.int16)`, `np.clip`, `np.load`, `np.frombuffer`, resample, stereo, PCM.

| File | Role | Status before fix |
|---|---|---|
| `analysis/datasets/prepare_corpus.py:41-50` | v1 loader `load_mono16k` | **BUGGY**: `sf.read(dtype="int32")`, `if max>32768: a/256`, `astype(np.int16)` → DATA-1 |
| `analysis/datasets/prepare_corpus_v2.py:66-72` | v2 loader `load_mono16k` | **BUGGY** (identical) |
| `analysis/datasets/build_final_testset.py:99-105` | heldout-v1 loader `load_mono16k` | **BUGGY** (identical) |
| `analysis/datasets/build_hybrid_splits.py:39` | `from build_final_testset import norm_stem, load_mono16k` | **BUGGY** via import |
| `analysis/datasets/audio_io.py` (NEW) | corrected loader `load_mono16k` / `load_source` | FIXED: validated PCM_16, `sf.read(dtype="int16")`, single-read SHA |
| `analysis/datasets/rebuild_corpora_v3.py` (NEW) | v3 rebuild of all corpora | uses `audio_io.load_source` |
| `analysis/datasets/prepare_corpus.py:80-89`, `prepare_corpus_v2.py:228-275`, `build_final_testset.py:200-256`, `build_hybrid_splits.py:170` | mixing arithmetic (`float64` segments, `np.clip(-32768,32767).astype(int16)`, clipped-sample counter) | OK: float math on int16 inputs, clip before cast, no overflow. `gain` recomputed from true powers in rebuild. |
| `analysis/benchmark/*.py` (run_benchmark, run_benchmark_v2, run_benchmark_full, run_candidates, run_audit_eval, tune_dev, samp_experiment, research/*, hybrid_explore) | evaluation/feature code | consume `np.load(...npy)` (int16) + `np.frombuffer(...gt.npy, uint8)` only; no flac/wav read, no scaling; integer features use int64/float64 internally. `webrtc_predict` uses `x.astype(np.int16).tobytes()` (already int16). |
| `tests/test_adv.py`, `tests/run_adv_cocotb.py` | cocotb real-audio subset | reads legacy `prepared/*.npy` (corrupted content at creation, but comparison is bit-exact RTL↔model so unaffected); no decode/scaling. |
| `analysis/benchmark/samp_experiment.py:61,99` | 8 kHz experiment `lowpass_decimate_2(...).astype(np.int16)` | OK: float filter then clip+cast; research-only |
| `analysis/endpoint/test_endpoint.py` | endpoint model tests/real-audio slice | check: uses stored npy samples (int16); no audio decode (verified by grep — no sf.read there) |
| `scripts/*.sh`, `scripts/test-parameters.py`, `scripts/check-xprop.py`, `formal/` | RTL/formal/lint/synth | no audio files read |

No stereo→mono conversion, no resampler, no additional scaling (`*256`, `/256`) exists outside the
four buggy loaders.

## 4. Root cause (recap, DATA-1)

`soundfile` returns PCM_16 left-aligned in int32: `i32 = sample16 << 16` (`i32>>16 == sf.read(int16)`
verified). The old code divided by 256 (as if 24-bit) then cast to int16 → `int16((sample*256) mod
65536)` (only the low 8 bits of each sample survive). All five legacy corpora (`prepared`,
`prepared-v2`, `prepared-final`, `prepared-hybrid-dev`, `prepared-holdout-v2`) contain this
corruption; see `docs/phase-10b.4-blocker-audio-corruption.md`.

## 5. Fix plan actually executed

1. New canonical loader `analysis/datasets/audio_io.py` (PCM_16 / 16 kHz / mono only; sample-exact
   `sf.read(dtype="int16")`; typed `AudioFormatError` for unsupported subtype/rate/channels/corrupt
   input; `load_source()` single-read + SHA-256 + provenance). Unit tests:
   `analysis/datasets/test_audio_io.py` (see `docs/phase-10b.4r-loader-validation.md`).
2. Legacy builders are NOT modified (kept as evidence of the bug + their hashes are referenced by
   the quarantined datasets). All new builds use `audio_io`.
3. `analysis/datasets/rebuild_corpora_v3.py` rebuilds ALL affected corpora into new versioned dirs
   (`prepared-v3*`), re-deriving labels from corrected audio, recording per-source provenance
   (file, SHA-256, subtype, rate, channels, dtype, loader version), and verifying that the set of
   source objects (ids, mixed noise_source/noise_start) is identical to the legacy manifests.
4. Legacy corpora remain on disk untouched, marked QUARANTINED / INVALIDATED evidence.

## 6. Verdict

One and only one defect class found (the 4 shared-loader copies); no other scaling/overflow or
channel/rate problem exists in the pipeline. Fixed loader is unit-tested sample-exact against
`sf.read(dtype="int16")`; rebuild is traceable to the same raw files by SHA-256.
