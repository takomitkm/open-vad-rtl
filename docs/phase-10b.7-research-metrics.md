# Phase 10B.7 — Research Metrics Framework (RM-10b.7-v1)

ADDITIVE by construction: `analysis/benchmark/research_metrics_10b7.py` (RM module) is a separate
file; the frozen `event_metrics_v2.py` (SHA `3ee959e1…`) is untouched, still imported by the
runner, and emitted side-by-side as the historical-compatibility view. No old result or name was
changed. Tests: `test_research_metrics_10b7.py` — **14/14 hand-computed cases PASS** (run
2026-12-26), including the two property tests the spec demands:

- **latch detector gets zero onset credit**: pred active everywhere over a late GT event ⇒
  `pre_active=1`, `at_onset=in_window=0`, `onset_lat_frames=[]`, `stuck_on=True`,
  `lead_frames=[40]` (test 2).
- **genuinely-timed detector scores**: exact alignment ⇒ `at_onset=1`, overhang 0 (test 1).

## 1. Grid conventions (identical to frozen stack)

Frame = 256 samples = 16 ms; GT events = runs ≥3 frames; pred runs merged across gaps ≤5 frames;
merged runs <3 frames dropped — same conventions as `EventMatchConfig`, so RM and v2 views are
comparable frame-for-frame, while measuring different quantities.

## 2. Metric families

### 2.1 Onset (no reward for pre-onset activation)
Per GT event, classify by the merged kept run containing/after the onset frame:
- `pre_active` + `lead_frames`: a run already started before GT onset (counted, NOT latency credit);
- `at_onset`: run starts exactly at onset;
- `in_window` + `onset_lat_frames`: first start after onset within 20 frames (320 ms, = v2
  onset_tol_ms);
- `late_or_miss`: nothing within the window.
True onset detection rate = (at_onset + in_window)/gt_events; missed = late_or_miss;
pre-onset activation rate = pre_active/gt_events. Aggregates report mean/median/P95 of
`onset_lat_frames` pooled per condition — **never averaged together with lead durations**.

### 2.2 Coverage (latch-proof)
`frame_coverage` (Σ gt∩pred / Σ gt), per-event union coverage (`event_coverage`, uses ANY run —
not capacity-1), `uncovered_events`, `multi_event_run_events` (covering run(s) also span another
GT event ⇒ the F6 signal), `runs_per_gt_event`. A latched detector can still score ~1.0 coverage
— which is honest (it DOES cover); the anti-gaming is that its onset rates, run structure and
background metrics all explode simultaneously.

### 2.3 Segmentation
`fragmented_events` / `intra_speech_false_releases` (≥2 merged runs inside one GT event), and gap
behaviour between GT events (raw frame state): `gaps_released` / `gaps_reentered` (within 16
frames) — separates "hangover absorbed the pause" from "released then re-latched" (F4/F5).

### 2.4 Release / background
`bg_false_runs/frames/ratio`, `bg_longest_false_run`, `stuck_on` (same numeric definitions as v2,
recomputed independently), `overhang_frames` per ended event (release latency past GT end; capped
at 250 frames with `overhang_capped` flag), `reentry_fast/reentry_pairs` (re-latch rate among
consecutive background false runs).

## 3. Aggregation & stability protocol (runner)

All experiments run through `run10b7_candidates.py` (fork-safe single read, per-recording rows +
aggregates). **Stability (spec §4/§7)**: per-condition distributions over recordings (std, p10/p50/p90
of event recall / coverage / false-active), per-SNR spread across the 4 SNRs, single-recording
dependence (worst-recording share), neighbour-perturbation sensitivity already established for the
baseline in 10B.6 (B0 cliff) — candidates are judged on the same basis.

## 4. Two-phase experiment discipline (spec §6)

- **Exploratory**: candidate parameter adjustments allowed ONLY with logged rationale
  (`exploratory-log.jsonl` records every change + trigger); outputs kept separately.
- **Confirmation**: once the shortlist is chosen, algorithm code, parameters, feature definitions,
  RM config and thresholds are frozen (recorded SHA-256) and the FULL v3-dev runs unchanged. No
  further adjustment after confirmation results exist; confirmation output files are written once
  (dirs refuse overwrite).
- `prepared-v3-heldout-v2` is never referenced by any runner path (only `prepared-v3-dev`).

## 5. GT classification limits (spec §2.5 — enforced in reporting)

- music/noise frames are **non-speech by CATEGORY**, not by annotation; sung speech inside music is
  unlabelled. Therefore: background FA/stuck metrics measure the data-defined task; the runner
  never phrases music-condition activation as "human-perceived misrecognition"; conclusions that
  would need frame-level music/song labels are marked INDECIDABLE in the decision doc.
- Clean-event classes carry the ±1-frame heuristic boundary error of the labels; RM windows (20
  frames) dominate that error scale.
- Heuristic labels are never presented as ground truth anywhere in this phase.

## 6. Anti-degenerate rules used when judging candidates (spec §7, PROVISIONAL gates)

Thresholds (frozen before confirmation; PROVISIONAL research gates, NOT product acceptance):
- onset credit only from `at_onset+in_window`; require **pre_active rate ≤ 20%** on mixed
  (a never-early-start clause — closes the G4 latch loophole);
- coverage honesty: `runs_per_gt_event` reported; a candidate with frame_coverage ≥0.9 and
  runs_per_gt_event < 0.5 is flagged latched (no release benefit credited);
- fragmentation: `intra_speech_false_releases ≤ 25%` of GT events on clean+mixed;
- background: `stuck_on` rate ≤ B0 (music-only and noise-only separately) AND
  `bg_longest_false_run` median ≤ B0 — release must be real, not extreme churn: reentry_fast
  ratio ≤ 40% guards against release/re-latch ping-pong;
- clean retention: `frame_coverage` and `at_onset+in_window` on clean ≥ 90% of B0 (sanity floor);
- stability: per-recording event-recall std and per-SNR spread reported; no aggregate accepted
  without its distribution.
