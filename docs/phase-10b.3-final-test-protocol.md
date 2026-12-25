# Phase 10B.3 — Final Held-out Test Protocol (FROZEN)

Version: `protocol-10b.3-v1` · frozen 2026-12-25 at commit base `5b1b7bd`.
No protocol element below may change without a version bump; old protocol and old results are
never rewritten. Any metric bug discovered later gets a NEW protocol version; results from
different protocol versions are never merged into one comparison table.

## 1. Objects under test (hash-pinned, from docs/phase-10b.3-baseline-freeze.md)

| Detector | Definition | Frozen at |
|---|---|---|
| `pcm-default` (BASELINE) | `PcmVadModel(frame_len=256, onset=1_000_000, offset=250_000, onset_frames=3, offset_frames=5)` | model/pcm_vad_model.py SHA 65085983… |
| `candidate-fixed` (ADVANCED) | run_candidates.features_signbit + candidate_predict(zcr_max=122, mod_shift=3, ema_shift=6, same hysteresis) | model/candidate_vad.py SHA (in freeze doc) |
| `webrtc-agg2` | webrtcvad aggressiveness 2, 30 ms frames, 10 ms hop, OR-aggregated to 16 ms grid; audited 16 kHz adapter from run_benchmark.py | analysis/benchmark/run_benchmark.py |

## 2. Signal contract

- Input SR: **16 kHz** (evaluation baseline; product rate decision NOT implied — see known-issues SAMP-1).
- PCM: signed 16-bit little-endian; frame = 256 samples = **16 ms**; non-overlapping; trailing
  partial frame dropped.
- Corpus: `datasets/prepared-final` (`openvad-final-heldout-v1`), every file integrity-checked
  against manifest sha256 at load (assert in driver); GT arrays read byte-exact.

## 3. Event matching rules — unchanged from Phase 10B.2 `EventMatchConfig()` defaults

- merge_gap_frames = 5 (80 ms); min GT event 3 frames; min pred event 3 frames;
- overlap_ratio threshold 0.5; greedy 1:1 matching by (earliest start, then max overlap);
- onset tolerance 320 ms; offset tolerance 500 ms;
- stuck-on: pred active ≥30 frames AND ≥50% of non-speech frames;
- GT segments shorter than min_event_frames are dropped from recall accounting (counted in
  `gt_too_short_dropped`); one_to_many overlap flagged per record.
No bug found in the 10B.2 definitions that would justify a version change — they are adopted verbatim.

## 4. Metrics (all per-recording, plus aggregates)

- Frame-level: tp/fp/fn/tn, precision, recall, F1, FPR, canonical `false_positive_frames_per_hour`
  (FP-frames per wall-clock hour; legacy alias never used in new tables).
- Event-level: tp/fp/fn_events, event precision/recall/F1, `false_events_per_hour`,
  onset/offset latency (mean/median/P95 per record), timely ratios, `longest_false_activation_s`,
  `false_active_ratio`, `fp_event_frame_mass`, `detector_stuck_on`.
- Aggregates per condition: mean / median / **P95** / **worst** (not mean-only), pooled FA/hours,
  stuck-on record counts, recording n and total seconds.
- Missing/undefined values (e.g. latency when no events): excluded from that statistic, count of
  exclusions preserved in per-recording rows; never imputed.

## 5. Statistical & failure rules

- No tuning anywhere: all three detectors run with section-1 pinned parameters; any parameter
  sweep on `prepared-final` is forbidden by definition of this set.
- Test-fail criteria for a run: manifest sha256 mismatch (ABORT), detector self-check failure
  (candidate bit-exact model re-check, baseline model-vs-golden), missing condition groups.
- Verdict thresholds for algorithm adoption are in docs/phase-10b.3-algorithm-decision.md §4
  (recall floor, FA ceilings) — set BEFORE looking at held-out results, from Phase 10B.2 dev/test
  evidence, and recorded here: **speech event recall ≥ 0.90 on mixed conditions; noise-only event
  FA/h ≤ baseline+25%; music-only event FA/h ≤ baseline (no regression)** — pass requires all three.

## 6. Reproduce

    cd ~/workspace/open-vad-rtl
    export LD_LIBRARY_PATH=~/workspace/_openvad_mig/python312/lib
    tools/venv/bin/python analysis/benchmark/run_final_eval.py --jobs 6
    tools/venv/bin/python analysis/benchmark/render_final_report.py

Outputs: `analysis/benchmark/results-final/{per-recording.csv,summary.csv,summary.json}`.
