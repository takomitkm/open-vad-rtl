# Phase 10B.2 Evaluation Methodology — Frame/Event Metric Separation (EVAL-1 fix)

Date: 2025-12-25 (local session 2026-12-25). New module: `analysis/benchmark/event_metrics_v2.py`
(configurable, documented matching rules) + regression suite
`analysis/benchmark/test_event_metrics_v2.py`. Historical modules and results
(`run_benchmark.py`, `event_metrics.py`, `results/`, `results-full/`, `results-audit/`) are
untouched. The 10B.1 simple API (`fp_event` over raw segments, no merging/short filtering)
remains importable and its outputs unchanged.

## 1. Field renaming (task 2.1)

`frame_metrics()` in `event_metrics_v2.py` computes the SAME numbers as the audited 10B.1
frame pipeline but exposes:

- `false_positive_frames_per_hour` — canonical name for FP-frames/wall-hour (was
  `false_alarms_per_hour`).
- `false_alarms_per_hour` — kept as a legacy alias with identical value and OLD (frame)
  semantics, explicitly deprecated in the docstring; never silently re-pointed.

All Phase 10B.2 reports use only the canonical name; event rates use the new names below.

## 2. Event-level metrics — configurable matching rules (task 2.2)

`EventMatchConfig` defaults (frame grid 16 ms @16 kHz):

| Parameter | Default | Rationale |
|---|---:|---|
| `min_event_frames` (GT) | 3 | ONSET_FRAMES=3 confirmation makes GT events shorter than 3 frames undetectable in principle; excluded and counted in `gt_too_short_dropped` (never silently matched) |
| `min_pred_event_frames` | 3 | symmetric: predicted bursts <3 frames are glitches, dropped and counted in `dropped_short_pred_events` |
| `merge_gap_frames` | 5 | predicted runs separated by ≤5 frames (80 ms = OFFSET_FRAMES) of inactivity are one event (hangover-tolerant: avoids counting confirmation jitter as new activations) |
| `overlap_ratio` | 0.5 | match iff overlap ≥ ceil(0.5·min(gt_len, pred_len)), ≥1 frame |
| `onset_tol_ms` / `offset_tol_ms` | 320 / 500 | timely-ratio tolerance (20 onset frames / ~31 offset frames); arbitrary but fixed, documented |
| `stuck_on_min_nonspeech` | 30 frames | recordings need ≥30 non-speech frames before stuck-on is judged |
| `stuck_on_frac` | 0.5 | longest false activation ≥ 50% of non-speech frames → `detector_stuck_on` |

Matching algorithm: GT segments in time order, best-overlap-first greedy 1:1 assignment to
merged predicted segments. Overlapping extra GT into one predicted segment is flagged via
`one_to_many` (merged pred event still matches only its own GT best-overlap; unmatched GTs
become `fn_events`). Unmatched predicted events are `fp_events`.

Boundary rule (explicit, tested): a run touching array start/end is counted as an event and
flagged (`gt_boundary_touch` / `pred_boundary_touch`) so truncation is auditable; events are
never silently extended across the boundary. Empty arrays / zero-frame / all-zero masks return
all-zero metrics without error.

## 3. Reported event metric set (per recording)

Counts: `gt_events`, `pred_events`, `tp_events`, `fp_events`, `fn_events`,
`true_events_per_hour`, `false_events_per_hour`, `gt_too_short_dropped`,
`dropped_short_pred_events`, `one_to_many`.

Precision/recall/F1 at event level: `event_precision`, `event_recall`, `event_f1`.

Latency (matched pairs, ms, positive = detector lags): `onset_lat_ms_{mean,median,p95}`,
`offset_lat_ms_{mean,median,p95}`, `timely_onset_ratio`, `timely_offset_ratio`.

Duration: `act_dur_ms_{mean,median,p95,max}`, `false_act_dur_ms_max`.

## 4. Stuck-on handling (task 2.3 — the "never turns off" case)

A detector that stays active across a whole non-speech recording produces ONE merged
predicted event; a naive event count would make it look benign. The v2 set therefore reports,
per recording, FOUR independent views so severity cannot hide:

1. `fp_events` (1 here) — count view.
2. `fp_event_frame_mass` — total frames inside unmatched predicted events (the whole file).
3. `false_active_ratio` = FP frames / non-speech frames (occupancy; for stuck-on ≈ 1.0).
4. `longest_false_activation_s` + `detector_stuck_on` boolean (≥50% of non-speech mass).

Aggregation (run_benchmark_v2) additionally reports per condition: stuck-on recording count,
max false-activation duration P95 across recordings, and mean false_active_ratio — so
"baseline on noise: ~1 event/rec but stuck-on in X of 91 recordings, occupancy 0.96" is the
complete story, which is precisely what the 10B.1 audit flagged as ambiguous.

## 5. Frame-level metrics — unchanged semantics (task 2.1 values)

tp/fp/fn/tn frame counts; `frame_precision`, `frame_recall`, `frame_f1`, `frame_fpr`
(FP frames/(FP+TN) over non-speech frames), `frame_fnr`,
`false_positive_frames_per_hour` (= 10B.1 fp·3600/seconds, canonical name),
`false_alarms_per_hour` legacy alias (same value, deprecated).

## 6. Regression tests (task 2.4 — all 10 required cases + extras)

`analysis/benchmark/test_event_metrics_v2.py` (run with the project venv, exit 0 = pass):

1. all-inactive pred: 0 events, no FP, GT fully missed.
2. all-active pred (stuck-on): exactly 1 merged event, stuck-on flagged, occupancy 1.0, mass = non-speech frames.
3. single short false blip (<3 frames): dropped from events, `dropped_short_pred_events`=1, frame metrics still see the FP frames.
4. continuous false activation: 1 fp_event + longest_false_activation = full span.
5. two events merged by gap ≤ merge_gap_frames: 1 pred event (and 1 TP), not 2.
6. two events separated by > gap: 2 events.
7. correct match with realistic 3-frame onset confirmation lag: TP, onset latency = +48 ms.
8. missed speech event: fn_event counted, recall reflects it.
9. partial overlap below ratio threshold: no match (FP+FN), at threshold: match (boundary check).
10. events clipped at array start/end: counted + flagged (`*_boundary_touch`), not dropped.
11. empty input: all zeros, no crash.
12. shorter-than-one-frame input (n=1): metrics defined, seconds correct.

## 7. What was NOT changed

- No detector, threshold, dataset or split touched; no historical result file modified.
- `event_metrics.py` (10B.1) left byte-identical; `run_audit_eval.py`/`results-audit/` preserved.
- Reports and result directories for 10B.2 are new paths only (see roadmap-status).
