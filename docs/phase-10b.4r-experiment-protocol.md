# Phase 10B.4R — Experiment Protocol `protocol-10b.4r-v1` (FROZEN)

Machine-readable spec: `analysis/benchmark/protocol-10b.4r-v1.json`
**Protocol hash (SHA-256 of that file): `b1fbb33a0aea20a77deeb7bbe83dddc2aa89807871e688a7ef79dc4aa58cbee0`**
Frozen 2026-12-25 BEFORE any Baseline/Advanced run on the corrected-audio corpus.
Any change is a new protocol id; different protocol versions are never merged into one table.

## 1. Scope

Re-validation of two hash-pinned, frozen detectors on the corrected-audio dev split
(`prepared-v3-dev`, dataset_version `openvad-v3-dev-v1`,
manifest SHA-256 `e6a768096d3256ec382d00929fafefe59b623d6aae8e65700a579c5308ba5b9b`):

- `pcm-default` — frozen Baseline (Phase 3 / 10B.3 freeze).
- `candidate-fixed` — frozen Advanced candidate (Phase 6 params).

**NOT in scope:** the sealed final heldout `prepared-v3-heldout-v2` is NOT evaluated.
No parameter is tuned. Historical (INVALIDATED) numbers are never mixed into these tables.

## 2. Input contract

- 16 kHz, signed 16-bit little-endian PCM, mono; posted corpus built with
  `analysis/datasets/audio_io.py` (loader SHA `3369215e…`, version `pcm16-direct-v1`).
- Frame = 256 samples = 16 ms, non-overlapping; each file's samples are a multiple of 256.
- Every file's SHA-256 is asserted against the manifest before use; a mismatch aborts.
- Ground truth: `prepared-v3-dev` labels (`<file>.gt.npy`): derived-energy-activity for clean and
  speech window of mixed (heuristic, explicit), constructive all-zero lead/tail for mixed
  (2 s = 125 frames each). GT is frozen with the dataset; no GT changes for this evaluation.

## 3. Detectors (pinned, imported — never re-implemented)

| id | role | code | params |
|---|---|---|---|
| `pcm-default` | frozen baseline | `model/pcm_vad_model.py` SHA `65085983…`, `rtl/pcm_vad.sv` SHA `42b723f2…`, driver `run_benchmark_v2.pcm_default_predict` | frame_len=256, sample_width=16, onset_thresh=1,000,000, offset_thresh=250,000, onset_frames=3, offset_frames=5 |
| `candidate-fixed` | frozen advanced | `model/candidate_vad.py` SHA `c365297a…`, features `analysis/benchmark/run_candidates.py` SHA `2380fe44…`, driver `run_benchmark_v2.candidate_fixed_predict` | same hysteresis + zcr_max=122, mod_shift=3, ema_shift=6 |

Important honesty note: both parameter sets were selected during earlier phases whose corpora
contained corrupted audio (DATA-1). They are frozen objects under retest in this phase — **not**
validated choices. This protocol does not re-tune them; the results will show whether they work
on corrected audio. Any parameter selection on corrected data is separate future work.

## 4. Metrics — adopted verbatim from Phase 10B.2 (`event_metrics_v2.py` SHA `3ee959e1…`)

Re-checked for this phase: no defect found in the frame/event definitions; they are adopted
without modification (no new metric version).

- Frame-level: `frame_precision`, `frame_recall`, `frame_f1`, `frame_fpr`, `fp_frames_total`,
  canonical `false_positive_frames_per_hour` (FP frames × 3600 / eval seconds).
- Event-level (`EventMatchConfig()` defaults, unchanged): merge_gap_frames=5 (80 ms),
  min_event_frames=3, min_pred_event_frames=3, overlap_ratio=0.5, onset_tol_ms=320,
  offset_tol_ms=500, stuck_on_min_nonspeech=30, stuck_on_frac=0.5; greedy capacity-1 matching;
  `tp/fp/fn_events`, `event_precision/recall/f1`, `false_events_per_hour` (per-recording),
  `onset_lat_ms_{mean,median,p95}`, `offset_lat_ms_{mean,median,p95}`,
  `false_active_ratio`, `longest_false_activation_s`, `detector_stuck_on`, `gt_too_short_dropped`,
  `one_to_many`.
- Same `run_benchmark_v2.pcm_default_predict` / `candidate_fixed_predict` functions used
  (no new detector adapter).

## 5. Aggregation (per condition × detector)

- `recordings` (n), `total_seconds`, `seconds_eval`.
- Means over recordings of frame precision/recall/F1/FPR.
- `fp_frames_total`; pooled `false_positive_frames_per_hour` = Σfp_frames×3600 / Σseconds_eval.
- `tp_events_total`, `fp_events_total`, `fn_events_total`; pooled `false_events_per_hour` =
  Σfp_events×3600 / Σseconds_eval.
- `event_precision_mean`, `event_recall_mean`, `event_f1_mean` (mean of per-recording values).
- Distribution block (`mean`, `median`, `p95`, `worst` over recordings) for: `false_active_ratio`,
  `longest_false_activation_s`, per-recording mean onset/offset latency (`onset_latency_ms`,
  `offset_latency_ms`).
- `stuck_on_records` count; totals of `gt_too_short_dropped`, `one_to_many`.

Missing/undefined values (e.g. latency on a recording with no matched events) are excluded from
that statistic; the per-recording rows keep the nulls; no imputation. Descriptive statistics only
(n = 80–100 per condition); no confidence-interval or significance claims are fabricated.

## 6. Failure conditions (abort, do not silently continue)

manifest sha256 mismatch; file length/dtype mismatch; missing/empty condition group; missing
detector output. Runner: `analysis/benchmark/run_v3_eval.py` SHA `5677a13a…`, command:

    tools/venv/bin/python analysis/benchmark/run_v3_eval.py \
      --staging ~/workspace/_openvad_mig/datasets/prepared-v3-dev \
      --out analysis/benchmark/results-v3-dev --split dev --jobs 6

Outputs: `analysis/benchmark/results-v3-dev/{per-recording.csv, summary.csv, summary.json}`.

## 7. Rules

- No tuning, no threshold/feature change, no GT change, no sample removal.
- Both detectors see byte-identical audio, GT, frame alignment and code.
- Heldout not opened, not evaluated, not used for anything in this phase.
- Legacy results/corpora remain INVALIDATED evidence and are not tabulated alongside these results.
