# Phase 10B.5 — Event Metrics Semantic Audit (event_metrics_v2)

Date: 2026-12-25 · module SHA `3ee959e1c45bef1e89cb8fff2f2894a96b86d27ab1818e2db3a0dacf51a55294`
(unchanged; no history was modified). Test:
`analysis/benchmark/test_metric_semantics_10b5.py` — **18 hand-computed synthetic cases, 18/18 PASS**
(assertions derived by hand from the documented rules before running the code).

## 1. Semantics confirmed case-by-case (spec §2 items 1–12)

| # | Question | Rule (proved by case) | Case |
|---|---|---|---|
| 1 | GT event boundaries | runs of consecutive active frames; <3 frames uncountable (`gt_too_short_dropped`) | 12 |
| 2 | Pred event boundaries | runs merged across gaps ≤5 frames, then <3-frame runs dropped | 9b, 11 |
| 3 | Matching | overlap ≥ ceil(0.5·min(gt_len, pred_len)), greedy max-overlap, GT time order | 5, 7 |
| 4 | one pred → many GT | first GT matched; other GTs get `one_to_many=1` and are **fn if no other run claims them** | 8 |
| 5 | one GT → many pred | capacity-1: best run becomes TP, others `fp_events` | 9 |
| 6 | overlap threshold effect | 1-frame overlap of a 10-frame GT (need 5) → no match (fp+fn) | 5 |
| 7 | merge / split / short filters | dropout ≤80 ms merges (1 event, no fp); >80 ms splits (extra fp) | 9b vs 15 |
| 8 | lead-noise false activation | activation ending before GT onset = fp event; ending inside but <need = still fp+fn | 4, 5 |
| 9 | onset latency, early start | pred start < GT start → **negative** onset latency (reported honestly) | 2, 6 |
| 10 | pred ends before GT onset | cannot match; counted fp | 4 |
| 11 | active after GT end | tail past GT end adds positive offset latency AND non-speech frames enter `longest_false_activation_s` / `false_active_ratio`, but NOT an extra fp event (same event) | 14 |
| 12 | recording boundary | touching segments counted + flagged `gt/pred_boundary_touch`; no endpoint padding is applied inside metrics (pre/post-roll is host-side, outside this module) | 16 |

Plus: perfect=1TP (case 1), delayed=+latency (3), missed first half=TP with big latency (7),
stuck-on threshold at 50% of non-speech mass (10, 10b), noise-only blip dropped (11),
empty/empty no div-zero (13).

## 2. §1 re-check of reported aggregates

`analysis/benchmark/diag10b5_recheck.py` recomputed every per-condition aggregate directly from
`results-v3-dev/per-recording.csv` (1838 rows) using the published definitions: **22 groups ×
all fields match `summary.csv` with 0 mismatches** (`recheck-aggregates.json`). The 10B.4R tables
are faithful to raw data.

## 3. Behaviour that is CORRECT but must be understood when reading the numbers

These are the load-bearing subtleties the diagnostics (§3-§5) lean on:

1. **Spanning a GT event does not create an fp event** (case 6/14): a detector that is already
   active before speech onset and stays active through offset yields `tp=1, fp=0` with negative
   onset latency; its false coverage appears in `false_active_ratio`,
   `longest_false_activation_s`, `fp_event_frame_mass` and `detector_stuck_on` instead.
   → mixed-condition "TP" therefore does NOT mean timely activation: 96.4% of music mixed TPs
   have pred active before GT onset (see mixed-failure analysis §3).
2. **Capacity-1 matching penalises one-long-run detectors on multi-segment GT** (case 8): each
   matched run claims exactly one GT event; extra covered GT events become fn + `one_to_many`.
   With heuristic GT averaging ~3.9 segments/mixed-recording, a never-releasing detector can
   register recall ≈ 1/3.9 ≈ 0.26 from structure alone even while "hearing" all the speech.
   This explains the music-condition event recall 0.47–0.49 (observed, §3): most GT events have
   an eligible pred run but the same run can only count once.
3. Event precision/recall/F1 are means of per-recording values; FA/h is pooled over seconds —
   documented asymmetry retained from 10B.2.

## 4. Verdict

No semantic BUG found in `event_metrics_v2.py`: every documented rule behaves as specified on
18 synthetic cases including all edge classes required by the spec. Two design consequences
(spanning→no-extra-fp; capacity-1→multi-segment fn) materially shape the mixed-condition numbers
and are documented here and in the analysis docs rather than silently accepted.
No new protocol version is needed; metric module and protocol `10b.4r`/`10b.2` definitions stand.

Reproduce: `tools/venv/bin/python analysis/benchmark/test_metric_semantics_10b5.py` (expect
`failing= 0`). Regression: `test_event_metrics_v2.py` 16/16 still passes unchanged (module untouched).
