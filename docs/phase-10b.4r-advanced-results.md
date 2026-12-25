# Phase 10B.4R — Frozen Advanced Candidate re-validation on corrected audio (dev split)

Protocol: `protocol-10b.4r-v1`; data: `prepared-v3-dev` (manifest `e6a76809…`);
detector: frozen `candidate-fixed` — `model/candidate_vad.py` SHA `c365297a…`, features
`run_candidates.py` SHA `2380fe44…`, params zcr_max=122, mod_shift=3, ema_shift=6, baseline
hysteresis (onset 1e6 / offset 250k / 3 / 5). **Nothing was tuned or modified.**
Outputs: `analysis/benchmark/results-v3-dev/` (same run as Baseline, identical audio/GT/frames).

**Prior conclusions are void.** The Phase 10B.3 "advanced rejected" (and every earlier
advanced statistic) was computed on corrupted audio (DATA-1) and must not be used. This is the
first measurement on correct audio. No pre-assumption about pass/fail was used.

## Result — the frozen Advanced candidate is effectively identical to the frozen Baseline

Across all 11 conditions the candidate and baseline summaries are the same except for tiny
deltas in the noise-mixed/noise-only conditions. Exact fields that differ (candidate vs baseline):

| condition | differing metric | candidate | baseline |
|---|---|---:|---:|
| clean | (none — all fields identical; ndiff frames = 0) | | |
| music-only | FP frames total / FP-frame-per-hour | 1,383,365 / 216,373.2 | 1,383,376 / 216,374.9 |
| music20/10/5/0 | (none — all fields identical) | | |
| noise-only | frame FPR mean; FP frames/h; FA ratio mean/median | 0.7079; 177,779.5; 0.7079/0.8804 | 0.7081; 177,789.3; 0.7081/0.8804 |
| noise20 | frame recall / precision / FPR; FP frames/h | 0.8023 / 0.5458 / 0.6927; 74,190.2 | 0.8027 / 0.5457 / 0.6933; 74,253.6 |
| noise10 | event FP total / FA per hour; frame recall 0.8569 vs 0.8575; FP-frames/h 75,720.0 vs 75,937.9 | 253 / 1,002.68 | 251 / 994.75 |
| noise5 | event FP total / FA per hour; frame F1 0.6836 vs 0.6832; FP-frames/h 77,019.9 vs 77,166.5 | 129 / 511.25 | 130 / 515.21 |
| noise0 | event FP total / FA per hour; frame recall 0.9607 vs 0.9608; FP-frames/h 79,663.3 vs 79,710.9 | 118 / 467.65 | 117 / 463.69 |

Totals over all conditions: TP events 1,161 vs 1,161 (identical); FP events 2,768 vs 2,766.
Stuck-on record counts identical in every condition (clean 0; music-only 67; noise-only 60;
music 16–19; noise 9–13). Onset/offset latency distributions identical in clean and all
music conditions; tiny n=1-event shifts in noise conditions.

## Why: the frozen ZCR gate is inert on real audio

Measured per-frame ZCR (count of sign transitions over the 256-sample frame) on corrected dev:

| condition | first-file true ZCR p10/p50/p90 | old corrupted audio (for the record) |
|---|---|---|
| clean | 5 / 12 / 83 | p50 123 (uniform-noise-like) |
| music-only | 2 / 4 / 44 | p50 127 |
| noise-only | 70 / 92 / 160 | p50 125 |
| noise20 | 1 / 2 / 6 | p50 125 |
| noise0 | 14 / 16 / 18 | p50 124 |

The candidate's `music_like = (EMA ZCR > 122) and steady` threshold (zcr_max=122) was chosen in
Phase 6 on the corrupted corpus where ZCR was uniform-noise-like ≈127. On real audio clean/music
ZCR medians are 4–12 and are far below 122; the gate fires almost never (only rare high-ZCR
frames in noise-only exceed it), so `candidate-fixed` reduces to the baseline FSM.
The old candidate's parameters are an artefact of the corrupted audio, not a valid feature
setting for real speech/music/noise.

## Verdict

- Frozen Advanced: **not adopted / not a meaningful candidate on corrected audio** (it equals
  the frozen baseline within 2 events / ~0.1% frames, and it does not fix any baseline problem).
- The earlier "advanced rejected" conclusion accidentally matches this outcome, but its numbers
  and reasoning were on corrupted data and remain invalid; this re-run replaces them.
- No advanced parameter is changed here (forbidden by protocol). Any future ZCR-based design must
  be re-derived from scratch on corrected data (true ZCR scale is 4–92, not ~127).
