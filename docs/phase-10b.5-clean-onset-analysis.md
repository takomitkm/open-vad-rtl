# Phase 10B.5 — Clean Onset Latency Long-Tail Analysis (prepared-v3-dev, frozen baseline)

From `results-10b.5-diagnostics/diagnostics.json` (`clean_onset`) + `worst-clean-onset.csv`
(12 worst matched events with frame energies). Event-level (all 286 matched GT events across the
80 clean recordings), baseline frozen params. Note this recomputes onset latency from raw runs
(event-weighted), which is why it differs from the summary table's mean-of-recording-means
(310.7 ms) — both are correct for their own weighting; documented here and in the metric audit.

## 1. Distribution

| statistic | value (ms) |
|---|---:|
| n events | 286 |
| mean | 96.6 |
| median | 48.0 (= 3 frames — the onset confirmation floor exactly) |
| p90 | 688.0 |
| p95 | 1228.0 |
| worst | 2736.0 |
| negative latencies | 30 events (10.5%) — activity already running before the GT segment |
| zero latencies | 0 |

## 2. Causes (quantified, spec §4 checklist)

1. **Threshold-vs-weak-beginning is the dominant cause.** For 179/286 matched events (62.6%)
   the frame **at the GT onset** has energy < ONSET_THRESH (1e6). The heuristic GT marks speech
   from the first frame ≥0.25×median RMS, but the frozen detector needs ≥1e6 energy units —
   typical LibriSpeech onsets (fricatives, soft starts) are well below both in energy terms
   (worst cases: energy at GT onset 20–99k, i.e. 1–10% of the threshold). The detector must wait
   until the utterance grows loud enough → tail of hundreds of ms to seconds.
2. **3-frame onset confirmation** explains the median exactly: 48 ms = 3×16 ms floor.
3. **Low-energy first syllables**: worst examples (8297-275154-0010 two events with energies
   153 and 6979 at onset vs threshold 1,000,000) show the run only starts after 100+ frames
   inside the segment (pred_start − gt_start = latency/16 ms).
4. **Wrong pred-run selection by the matcher:** not a driver — the capacity-1 max-overlap rule
   picked sensible runs; `gap_from_prev_run` in the CSV shows many late starts are separate runs
   after an earlier lead/previous-event tail, not mis-merged ones.
5. **Endpoint pre-roll: irrelevant here.** The metric grid has no pre/post-roll; pre-roll exists
   only in the Phase 9 host model and does not enter these latencies (spec §4 question answered:
   no effect on reported onset time).
6. **GT onset bias direction:** the heuristic onset is early-conservative (0.25×median), so part
   of the "latency" is GT starting before audible loudness — an interaction between heuristic GT
   and the absolute energy threshold, listed under GT review §. Systematic: 60/80 recordings'
   first GT frame also has energy < ONSET (gt_structure.first_gt_energy_below_onset = 60).

## 3. Reproducible timelines for the worst samples

`worst-clean-onset.csv` rows: recording, gt_start/gt_end, pred_start, latency, energy at GT onset,
the 10 frame energies preceding onset, and the previous pred run end. Example (worst, 2736 ms):
`8842-302196-0005` gt_start 186, pred_start 357; energy at GT onset 703,893 (0.7×threshold); the
preceding 10 frames ramp from ~19.7k → threshold crossing happens ~171 frames (2.7 s) later.
Every row's cause field shows `below_onset_thresh_at_onset=True`.

## 4. Verdict

The long tail is **real detector behaviour on real weak onsets**, not a metric artefact and not
a GT bug: absolute energy threshold 1e6 vs fricative/soft starts (1e4–7e5) + 3-frame confirmation.
Any future parameter or Hybrid study must treat onset latency as an energy-threshold problem
(assumption for follow-up, not a claim), distinct from the stuck-on/release problem.
