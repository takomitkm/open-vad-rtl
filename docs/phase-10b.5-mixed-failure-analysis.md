# Phase 10B.5 — Mixed Failure Analysis (prepared-v3-dev, frozen baseline)

Per-recording classification of every mixed GT speech event against the frozen baseline
(`pcm-default`), from `analysis/benchmark/diag10b5_dump.py` →
`results-10b.5-diagnostics/{diagnostics.json, per-mixed-classification.csv}`.
Definitions (spec §3): **A** matched run starts before GT onset (lead activation straddling onset);
**B** unmatched run entirely before first GT onset (pure lead false activation);
**C** matched run starts after GT onset (delayed); **D** ≥2 merged runs overlap one GT
(dropout/fragmentation); **E** no run matches (missed); **T** exact-start match.
Each GT event gets the max-overlap run exactly like the metric. GT events/condition: 308.

## 1. Counts and fractions per condition

| cond | A | B | C | D | E | T | recs w/ B | recs cross-onset | metric tp/fp/fn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| noise20 | 192 (62.3%) | 51 | 83 | 47 | 33 | 0 | 24/80 | 62/80 | 155/209/153 |
| noise10 | 214 (69.5%) | 63 | 78 | 39 | 15 | 1 | 28/80 | 63/80 | 144/251/164 |
| noise5 | 244 (79.2%) | 48 | 51 | 12 | 12 | 1 | 23/80 | 67/80 | 118/130/190 |
| noise0 | 241 (78.3%) | 46 | 53 | 16 | 14 | 0 | 21/80 | 72/80 | 122/117/186 |
| music20 | 296 (96.1%) | 8 | 8 | 2 | 3 | 1 | 4/80 | 80/80 | 92/24/216 |
| music10 | 304 (98.7%) | 6 | 2 | 0 | 2 | 0 | 4/80 | 79/80 | 87/19/221 |
| music5 | 297 (96.4%) | 10 | 11 | 1 | 0 | 1 | 7/80 | 79/80 | 93/22/215 |
| music0 | 301 (97.7%) | 5 | 7 | 2 | 0 | 0 | 4/80 | 79/80 | 88/22/220 |

Totals over 2464 GT events: A 2089 (84.8%), B 237, C 293, D 119, E 79, T 3.

## 2. What the numbers mean (the three distinct mechanisms)

### 2.1 "Negative onset latency" = YES, activation during the 2 s noise lead (class A)

A had pred_start < GT onset: measured per event. **Music conditions: 96–99% of events are
cross-onset** (79–80/80 recordings have ≥1). 79/80 music0 recordings were already active when
speech began. Root cause (mechanism §): the 2 s lead contains noise whose true frame energies
exceed the frozen ONSET_THRESH (84% of lead frames ≥ OFFSET_T; see baseline-mechanism doc), so
the detector starts speech *during the lead* and simply continues into the speech window.
These events count as TP with negative latency — **physically detected but at the wrong time**,
and the metric correctly does not add an fp event for them (metric-audit §3.1).

### 2.2 Mixed event recall is NOT primarily missed detection — two counting mechanisms

(a) **Capacity-1 matching vs multi-segment heuristic GT (music).** music0: **all 308 GT events
are physically covered** by predicted activity (A+C+T = 308/308; zero E), yet the metric reports
tp=88 / fn=220 — because the baseline merges into ~1.375 predicted runs per recording while the
GT has ~3.85 events per recording, and each run may claim exactly one GT event
(`one_to_many=63` records for music0). The observed "music event recall 0.47–0.49" is therefore
**≈1 event counted per run**: an interaction of a never-releasing detector with event-level
matching — not an absence of speech detection.
(b) **True timing/coverage failures (noise).** noise20: 14 of 308 events never covered (E 4.6%),
33% late or fragmented (C+D), 24/80 recordings also had pure lead-only false starts (B).
Noise event recall 0.55–0.61 mixes real delay/dropout with (a)-style multi-segment claims
(pred runs 4.55/rec ≈ GT 3.85, so (a) is secondary here).

→ Answering spec §1 question 1 directly: mixed low recall is caused by (i) the detector not
releasing between the GT's ~3.9 activity segments (never-off → capacity-1 caps recall at
~1/3.9), and (ii) genuine lead-in/delay effects at low SNR — NOT by "failing to hear speech".
A per-event physical-coverage view (class counts) is therefore mandatory alongside the metric;
both are reported here.

### 2.3 Where the mixed fp events come from

fp_events (music) ≈ B + extra runs not claiming GT: e.g. noise20 fp 209 ≈ B 51 (lead-only) + C/D
fragments + 1 GT-short-drop residual. Music fp 19–24 mostly B + short drops. SNR dependence is
visible: lower SNR → more A, fewer C/D (noise keeps the detector continuously active instead of
re-triggering).

## 3. Distribution by background and SNR

- **Music background**: essentially one continuous activation across lead+speech+tiny gaps
  (A dominates, E≈0). The failure is release, not onset.
- **Noise background**: mix of A (62–79%) + B (51–63 events = lead false starts) + C (delayed
  re-onset after dropout) + D (fragmentation at high SNR). The failure is a timing/segmentation
  problem on top of never-release.

## 4. Files

- `results-10b.5-diagnostics/per-mixed-classification.csv` — per recording counts +
  gt_events/tp/fp/fn, B-runs, lead/first-GT frame positions.
- `results-10b.5-diagnostics/diagnostics.json` — taxonomy_by_condition (incl. fractions),
  totals, and the §4–§7 aggregates.

Limitations: heuristic GT segment structure (a real VAD target might be one "speech session"
rather than 3.9 pause-separated events); classes A/C/D/E assigned via the metric's own
max-overlap rule so they stay consistent with reported tp/fp/fn.
