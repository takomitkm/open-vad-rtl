# Phase 10B.4R — Frozen Baseline re-validation on corrected audio (dev split)

Protocol: `protocol-10b.4r-v1` (spec hash `b1fbb33a…`), frozen before this run.
Data: `prepared-v3-dev` (openvad-v3-dev-v1, manifest SHA `e6a76809…`), 919 files / 9.19 h.
Detector: frozen `pcm-default` (baseline model SHA `65085983…`, RTL SHA `42b723f2…`; params
frame_len=256, onset 1,000,000, offset 250,000, 3/5 frames) — **not tuned**.
Metrics: `event_metrics_v2.py` SHA `3ee959e1…`, EventMatchConfig defaults (unchanged from 10B.2).
Outputs: `analysis/benchmark/results-v3-dev/{per-recording.csv,summary.csv,summary.json}`.

**VALIDITY NOTE.** Every Baseline number from Phases 5–10B.3 was computed on corrupted audio
(DATA-1) and is **INVALID** — it must not be compared with, or printed next to, the numbers below.
The table below is the first Baseline evaluation on correctly decoded audio. It is a **dev**
result, not a final heldout acceptance (the sealed `prepared-v3-heldout-v2` was NOT run).

## Results (baseline, dev)

| cond | n | s | FrameP | FrameR | FrameF1 | FrameFPR | FPframe/h | TP/FP/FN ev | EvtP | EvtR | EvtF1 | FPev/h | stuck | FA ratio med/p95 | longestFA med/p95/worst s | onset mean/med/p95/worst ms | offset mean/med/p95/worst ms |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---|---|---|
| clean | 80 | 588 | 0.9767 | 0.8423 | 0.8964 | 0.0892 | 4412 | 262/145/46 | 0.7059 | 0.8777 | 0.7460 | 887.2 | 0 | 0.082/0.218 | 0.06/0.06/0.08 | 310.7/96.0/1412.8/2608.0 | -129.3/-4.2/739.4/3344.0 |
| music20 | 80 | 908 | 0.4773 | 0.9856 | 0.6324 | 0.9785 | 105198 | 92/24/216 | 0.9498 | 0.4841 | 0.5748 | 95.1 | 19 | 0.994/0.996 | 2.42/2.59/2.69 | -2160.8/-2352.0/-180.9/784.0 | 6494.7/4784.0/18956.8/24912.0 |
| music10 | 80 | 908 | 0.4827 | 0.9972 | 0.6408 | 0.9715 | 104441 | 87/19/221 | 0.9409 | 0.4728 | 0.5553 | 75.3 | 17 | 0.994/0.995 | 2.41/2.58/2.69 | -2198.6/-2344.0/-896.8/32.0 | 6402.6/4912.0/17558.4/24912.0 |
| music5 | 80 | 908 | 0.4832 | 0.9962 | 0.6408 | 0.9684 | 104049 | 93/22/215 | 0.9371 | 0.4948 | 0.5669 | 87.2 | 18 | 0.993/0.996 | 2.42/2.58/2.69 | -2069.2/-2320.0/-215.0/1072.0 | 6292.8/4752.0/18061.6/21584.0 |
| music0 | 80 | 908 | 0.4912 | 0.9952 | 0.6473 | 0.9521 | 102634 | 88/22/220 | 0.9357 | 0.4757 | 0.5554 | 87.2 | 16 | 0.994/0.996 | 2.40/2.59/2.64 | -2125.5/-2336.0/-410.9/1296.0 | 6465.0/4784.0/18090.4/24912.0 |
| noise20 | 80 | 908 | 0.5457 | 0.8027 | 0.5951 | 0.6933 | 74254 | 155/209/153 | 0.7091 | 0.6112 | 0.5381 | 828.3 | 9 | 0.870/0.994 | 2.27/2.56/2.61 | -943.3/-1424.0/1291.2/3536.0 | 2845.2/2000.0/8174.4/24912.0 |
| noise10 | 80 | 908 | 0.5672 | 0.8575 | 0.6449 | 0.6945 | 75938 | 144/251/164 | 0.6993 | 0.6150 | 0.5179 | 994.8 | 9 | 0.885/0.995 | 2.21/2.59/2.69 | -892.4/-896.0/785.1/2256.0 | 3327.2/2464.0/12719.2/21584.0 |
| noise5 | 80 | 908 | 0.5725 | 0.9314 | 0.6832 | 0.7122 | 77166 | 118/130/190 | 0.7842 | 0.5659 | 0.5481 | 515.2 | 13 | 0.874/0.996 | 2.29/2.58/2.69 | -1293.0/-1960.0/181.2/760.0 | 4631.7/3498.7/16984.8/24912.0 |
| noise0 | 80 | 908 | 0.5652 | 0.9608 | 0.6909 | 0.7453 | 79711 | 122/117/186 | 0.7872 | 0.5531 | 0.5391 | 463.7 | 10 | 0.969/0.995 | 2.27/2.56/2.69 | -1311.6/-1992.0/437.3/1552.0 | 4541.9/2896.0/13798.4/24912.0 |
| music-only | 100 | 23016 | 0.0000 | 0.0000 | 0.0000 | 0.9595 | 216375 | 0/1508/0 | 0.0000 | 0.0000 | 0.0000 | 235.9 | 67 | 0.972/0.999 | 130.10/295.56/962.08 | — | — |
| noise-only | 99 | 2197 | 0.0000 | 0.0000 | 0.0000 | 0.7081 | 177789 | 0/319/0 | 0.0000 | 0.0000 | 0.0000 | 522.7 | 60 | 0.880/0.999 | 5.76/71.44/135.65 | — | — |

Columns: FrameP/R/F1/FPR = mean of per-recording values; FPframe/h = pooled fp_frames×3600/Σs;
TP/FP/FN ev = event totals; EvtP/R/F1 = mean of per-recording values; FPev/h = pooled event FP/h;
stuck = recordings flagged detector_stuck_on; FA ratio = false_active_ratio distribution over
recordings; longestFA = longest false activation over recordings (median/P95/worst);
onset/offset = distribution over recordings of per-recording mean latency (mean/median/P95/worst).
`onset/latency` is negative when the predicted event starts before the GT event (e.g. activation
already running through the noise lead-in). `one_to_many` totals: 28 (clean), 56–68 (mixed).

## Honest reading of the numbers (no spin)

On corrected audio the frozen Baseline behaves **substantially worse** than the invalidated
corrupted-era numbers suggested:

- **Clean**: frame recall 0.8423 (15.8% speech frames missed), frame precision 0.9767, frame FPR
  0.0892; event precision 0.7059, event recall 0.8777, event F1 0.7460; 145 FP events in 588 s
  (887.2/h). Onset latency is long-tailed: mean 310.7 ms, p95 of per-recording means 1412.8 ms.
- **Mixed conditions**: event recall only 0.47–0.62 (music 0.473–0.495, noise 0.553–0.615);
  event F1 0.52–0.57; event FA 75–995/h. Frame FPR 0.69–0.98 (it stays active across
  non-speech). Onset latency is large-negative: the detector is usually already active from
  the 2 s noise/music lead-in before speech starts.
- **Pure music**: frame FPR 0.9595, 1,383,376 FP frames, event FA 235.9/h, 67/100 recordings
  stuck-on, median longest false activation 130.1 s, worst 962.1 s; event F1 = 0.
- **Pure noise**: frame FPR 0.7081, event FA 522.7/h, 60/99 stuck-on, median longest false
  activation 5.76 s, worst 135.6 s; event F1 = 0.

This is a true measurement of the **frozen** baseline on correctly decoded audio; its parameters
were never tuned on this data (and the spec forbids tuning this phase). Parameters being frozen,
this table is descriptive, not a claim that the baseline is good.

## Limits of this evidence

- **Heuristic GT** (derived-energy-activity, not human annotation; ±1 frame + smoothing); see
  `phase-10b.4r-ground-truth-audit.md`. Dev split only — **NOT** the final heldout acceptance.
- Per-condition n = 80–100 recordings; no confidence intervals or significance claims.
- **Do not compare** these numbers to any pre-10B.4R Baseline result (all invalid, DATA-1).
