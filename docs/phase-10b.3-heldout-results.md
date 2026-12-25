# Phase 10B.3 — FINAL Held-out Evaluation Results (openvad-final-heldout-v1)

Protocol `protocol-10b.3-v1` (frozen BEFORE this run, see `phase-10b.3-final-test-protocol.md`).
Corpus: `datasets/prepared-final` — data objects proven disjoint from every historical
manifest/results set (`phase-10b.3-dataset-independence.md`). Detectors hash-pinned
(freeze doc). split="final"; NO tuning of any kind was performed on this set.
GT note: derived-energy-activity labels are HEURISTIC, not human annotation; mixed
lead/tail boundaries are exact by construction (`phase-10b.3-gt-audit-heldout.md`).

## Final split — per condition x detector

| Condition | n | Det | FrameF1 | FrameRec | FramePrec | FrameFPR | FP-frame/hr | FP events | FP ev/hr | EvtPrec | EvtRec | EvtF1 | stuck-on | FA ratio med/p95 | longest-FA med/p95/worst | onset ms | offset ms |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| clean | 80 | pcm-default | 0.9829 | 0.9925 | 0.9754 | 0.2334 | 4177.6 | 0 | 0.0 | 1.0 | 0.8894 | 0.9175 | 5 | 0.0/1.0 | 0.0/0.432/0.48 | 2.2 | 1047.8 |
| clean | 80 | candidate-fixed | 0.9533 | 0.9441 | 0.9754 | 0.2334 | 4177.6 | 57 | 316.65 | 0.8233 | 0.8956 | 0.7851 | 5 | 0.0/1.0 | 0.0/0.432/0.48 | 417.0 | -76.6 |
| clean | 80 | webrtc-agg2 | 0.9859 | 0.9967 | 0.9767 | 0.281 | 3933.1 | 1 | 5.56 | 0.9938 | 0.8894 | 0.9163 | 3 | 0.0/1.0 | 0.0/0.32/0.432 | -38.8 | 1026.2 |
| music-only | 100 | pcm-default | 0.0 | 0.0 | 0.0 | 0.9922 | 223803.0 | 113 | 15.98 | 0.0 | 0.0 | 0.0 | 99 | 0.9977/0.9998 | 182.776/632.1856/760.208 |  |  |
| music-only | 100 | candidate-fixed | 0.0 | 0.0 | 0.0 | 0.1061 | 24977.2 | 983 | 139.02 | 0.0 | 0.0 | 0.0 | 0 | 0.0661/0.3069 | 4.064/24.848/83.712 |  |  |
| music-only | 100 | webrtc-agg2 | 0.0 | 0.0 | 0.0 | 0.9914 | 223649.4 | 122 | 17.25 | 0.0 | 0.0 | 0.0 | 99 | 0.996/0.9999 | 177.224/632.2192/760.304 |  |  |
| music20 | 80 | pcm-default | 0.7429 | 1.0 | 0.6047 | 0.9869 | 76720.6 | 0 | 0.0 | 1.0 | 0.8831 | 0.9133 | 61 | 0.992/0.9936 | 2.0/2.4344/2.528 | -2019.0 | 3063.2 |
| music20 | 80 | candidate-fixed | 0.0704 | 0.064 | 0.1273 | 0.1317 | 10182.3 | 44 | 163.63 | 0.1104 | 0.1313 | 0.1144 | 2 | 0.0/0.6296 | 0.0/2.0/2.0 | 6674.6667 | -1772.0 |
| music20 | 80 | webrtc-agg2 | 0.7423 | 1.0 | 0.604 | 0.9901 | 76966.1 | 0 | 0.0 | 1.0 | 0.8831 | 0.9133 | 66 | 0.996/0.9968 | 2.0/2.464/2.56 | -2051.0 | 3045.4 |
| music10 | 80 | pcm-default | 0.7425 | 1.0 | 0.604 | 0.9923 | 77118.5 | 0 | 0.0 | 1.0 | 0.8831 | 0.9133 | 62 | 0.992/0.9936 | 2.0/2.4344/2.528 | -2019.0 | 3084.6 |
| music10 | 80 | candidate-fixed | 0.0661 | 0.055 | 0.1465 | 0.0754 | 6054.3 | 40 | 148.76 | 0.1348 | 0.1629 | 0.1344 | 0 | 0.0/0.3071 | 0.0/1.284/2.432 | 5265.0 | -3606.0 |
| music10 | 80 | webrtc-agg2 | 0.7419 | 1.0 | 0.6032 | 0.9958 | 77386.3 | 0 | 0.0 | 1.0 | 0.8831 | 0.9133 | 66 | 0.996/0.9968 | 2.0/2.4488/2.56 | -2051.0 | 3068.6 |
| music5 | 80 | pcm-default | 0.7425 | 1.0 | 0.604 | 0.9923 | 77118.5 | 0 | 0.0 | 1.0 | 0.8831 | 0.9133 | 62 | 0.992/0.9936 | 2.0/2.4344/2.528 | -2019.0 | 3084.6 |
| music5 | 80 | candidate-fixed | 0.1273 | 0.0979 | 0.4948 | 0.1154 | 8984.8 | 67 | 249.17 | 0.4296 | 0.6046 | 0.4602 | 1 | 0.0205/0.563 | 0.08/1.892/2.112 | 1077.3333 | -5828.8889 |
| music5 | 80 | webrtc-agg2 | 0.7418 | 1.0 | 0.6031 | 0.9962 | 77416.0 | 0 | 0.0 | 1.0 | 0.8831 | 0.9133 | 66 | 0.996/0.9968 | 2.0/2.464/2.56 | -2051.0 | 3068.6 |
| music0 | 80 | pcm-default | 0.7425 | 1.0 | 0.604 | 0.9923 | 77118.5 | 0 | 0.0 | 1.0 | 0.8831 | 0.9133 | 62 | 0.992/0.9936 | 2.0/2.4344/2.528 | -2019.0 | 3084.6 |
| music0 | 80 | candidate-fixed | 0.437 | 0.377 | 0.6207 | 0.3409 | 26404.1 | 273 | 1015.26 | 0.3171 | 0.959 | 0.4537 | 4 | 0.304/0.6219 | 1.016/2.0/2.112 | 684.9325 | -4713.4988 |
| music0 | 80 | webrtc-agg2 | 0.7418 | 1.0 | 0.6031 | 0.9962 | 77416.0 | 0 | 0.0 | 1.0 | 0.8831 | 0.9133 | 66 | 0.996/0.9968 | 2.0/2.464/2.56 | -2051.0 | 3068.6 |
| noise-only | 99 | pcm-default | 0.0 | 0.0 | 0.0 | 0.928 | 215677.9 | 137 | 171.5 | 0.0 | 0.0 | 0.0 | 88 | 0.9955/0.9995 | 12.768/72.7328/398.016 |  |  |
| noise-only | 99 | candidate-fixed | 0.0 | 0.0 | 0.0 | 0.4604 | 67694.5 | 184 | 230.33 | 0.0 | 0.0 | 0.0 | 34 | 0.3996/0.9981 | 2.832/26.1632/37.472 |  |  |
| noise-only | 99 | webrtc-agg2 | 0.0 | 0.0 | 0.0 | 0.9274 | 215064.5 | 181 | 226.57 | 0.0 | 0.0 | 0.0 | 86 | 0.9976/0.9997 | 12.432/72.72/398.032 |  |  |
| noise20 | 80 | pcm-default | 0.7492 | 0.9998 | 0.6141 | 0.9487 | 73860.8 | 13 | 48.35 | 0.9515 | 0.8831 | 0.8767 | 56 | 0.992/0.9936 | 2.0/2.4344/2.528 | -1873.6 | 2945.2 |
| noise20 | 80 | candidate-fixed | 0.3952 | 0.4992 | 0.3582 | 0.4468 | 34641.4 | 46 | 171.07 | 0.4353 | 0.5102 | 0.4383 | 25 | 0.3453/0.9923 | 0.928/2.3248/2.48 | -958.0444 | 1404.6222 |
| noise20 | 80 | webrtc-agg2 | 0.7513 | 0.9993 | 0.6166 | 0.9395 | 73068.7 | 22 | 81.82 | 0.9123 | 0.8894 | 0.8585 | 55 | 0.996/0.9967 | 2.0/2.4488/2.56 | -1843.9 | 2791.6 |
| noise10 | 80 | pcm-default | 0.7537 | 0.9996 | 0.6189 | 0.937 | 72927.3 | 13 | 48.35 | 0.9406 | 0.8831 | 0.8767 | 52 | 0.992/0.9936 | 2.0/2.4344/2.528 | -1837.8 | 2908.8 |
| noise10 | 80 | candidate-fixed | 0.3551 | 0.4163 | 0.3666 | 0.393 | 30275.4 | 64 | 238.01 | 0.3679 | 0.4796 | 0.3832 | 18 | 0.2181/0.992 | 0.84/2.0968/2.416 | 293.3333 | -299.8095 |
| noise10 | 80 | webrtc-agg2 | 0.7536 | 1.0 | 0.6188 | 0.9389 | 73098.4 | 16 | 59.5 | 0.9312 | 0.8831 | 0.8692 | 55 | 0.996/0.9968 | 2.0/2.464/2.56 | -1852.2 | 2889.2 |
| noise5 | 80 | pcm-default | 0.7473 | 1.0 | 0.6106 | 0.9663 | 75181.0 | 11 | 40.91 | 0.949 | 0.8831 | 0.8767 | 54 | 0.992/0.9936 | 2.0/2.4344/2.528 | -1959.2 | 2952.2 |
| noise5 | 80 | candidate-fixed | 0.4061 | 0.4969 | 0.4599 | 0.4932 | 37735.5 | 80 | 297.51 | 0.4815 | 0.6548 | 0.51 | 21 | 0.432/0.992 | 1.504/2.02/2.432 | -406.4286 | -1280.7625 |
| noise5 | 80 | webrtc-agg2 | 0.7489 | 1.0 | 0.6127 | 0.9577 | 74519.0 | 28 | 104.13 | 0.911 | 0.8831 | 0.8498 | 57 | 0.996/0.9968 | 2.0/2.464/2.56 | -1889.8 | 2927.4 |
| noise0 | 80 | pcm-default | 0.7716 | 0.9992 | 0.6429 | 0.8834 | 68851.4 | 23 | 85.53 | 0.9125 | 0.8894 | 0.8569 | 50 | 0.992/0.9936 | 2.0/2.4168/2.528 | -1740.8 | 2727.3 |
| noise0 | 80 | candidate-fixed | 0.6007 | 0.623 | 0.6851 | 0.4905 | 38245.0 | 252 | 937.16 | 0.4642 | 0.9404 | 0.5401 | 16 | 0.3876/0.992 | 1.08/2.244/2.48 | 346.7337 | -1840.5 |
| noise0 | 80 | webrtc-agg2 | 0.7717 | 1.0 | 0.6423 | 0.8811 | 68654.3 | 52 | 193.38 | 0.8769 | 0.8894 | 0.8242 | 51 | 0.996/0.9968 | 2.0/2.4488/2.56 | -1760.7 | 2671.6 |

## Adoption verdict vs pre-registered thresholds (protocol §5)

- T1 mixed(noise) event recall ≥0.90: advanced 0.4796 → **FAIL** (baseline min 0.8831)
- T2 noise-only event FA/h ≤ baseline+25%: advanced 230.33 vs 171.50 (cap 214.38) → **FAIL**
- T3 music-only event FA/h ≤ baseline: advanced 139.02 vs 15.98 → **FAIL**
- Overall gate (all three): **FAIL**

## Headline comparisons (final set)

- Noise-only event FA/h — baseline 171.5 vs advanced 230.33 vs WebRTC 226.57.
- Music-only event FA/h — baseline 15.98 vs advanced 139.02 vs WebRTC 17.25.
- Noise-only stuck-on — baseline 88 vs advanced 34 vs WebRTC 86.
- Music-only stuck-on — baseline 99 vs advanced 0 vs WebRTC 99.
- Clean event F1 — baseline 0.9175 vs advanced 0.7851 vs WebRTC 0.9163.
- Noise0 event F1 — baseline 0.8569 vs advanced 0.5401 vs WebRTC 0.8242.

## Consistency with the previously-informed test split (context, not independent)

Compare against `docs/phase-10b.2-benchmark-results.md` (test split): if final-set verdicts
match the historical test split, the prior exposure did not materially bias conclusions;
if they diverge, treat historical conclusions as suspect. Numbers are listed side by side
in the algorithm-decision doc.

Per-recording rows: `analysis/benchmark/results-final/per-recording.csv`.
