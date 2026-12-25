# Phase 10B.4R — Ground-Truth Audit (rebuilt corpora, true audio)

Date: 2026-12-25 · audit script `analysis/datasets/audit_v3_corpora.py` (SHA `8256c6af…` after the
check fix; raw outputs in `analysis/benchmark/results-10b4r/audit-*.json` + `audits.log`).
All four rebuilt corpora: **result PASS** (`AUDITS_DONE rc=0`).

## 1. Labels are RE-DERIVED on corrected audio (rule unchanged)

The label derivation law is unchanged from Phase 10B.2 (`RMS >= 0.25×median`, gap-fill ≤5,
min-run ≥3, constructive 2 s lead/tail for mixed). Only the audio fed into it was corrected,
so the label values legitimately changed. No rule was tuned to improve any detector.

## 2. Machine checks per corpus (all PASS)

| corpus | entries | integrity violations (len/gt/sha/dtype/mod) | lead violations | tail violations | GT identical across 8 SNR variants |
|---|---:|---|---:|---:|---|
| prepared-v3 | 1120 | 0 | 0 | 0 | True (80 utts) |
| prepared-v3-dev | 919 | 0 | 0 | 0 | True (80 utts) |
| prepared-v3-heldout-v1 | 919 | 0 | 0 | 0 | True (80 utts) |
| prepared-v3-heldout-v2 | 919 | 0 | 0 | 0 | True (80 utts) |

Integrity covers: `samples % 256 == 0`, `len(gt) == samples/256`, SHA-256 of every `.npy`
equals manifest, dtype int16, length equals samples. Lead/tail: 125 frames (2.000 s) all-zero
on 640/640 mixed files. Cross-SNR: all 8 variants of each utterance carry byte-identical GT.

## 3. Label distributions — true audio vs the old (invalid) corrupted corpus

| statistic (clean) | corrupted-era (10B.3/10B.2) | rebuilt v3 `dev` / `heldout-v2` / `heldout-v1` / `v3` |
|---|---|---|
| speech_fraction p10/p50/p90 | 0.78–0.97 / 1.00 / 1.00 | dev 0.700/0.807/0.863 · ho-v2 0.709/0.786/0.870 · ho-v1 0.709/0.785/0.871 · v3 0.706/0.797/0.936 |
| all-one clean files | 52–58 of 80 | dev 1/80 · ho-v2 0/80 · ho-v1 1/80 · v3 6/80 |
| all-zero clean files | 0 | 0 (all) |
| min clean speech_fraction | — | 0.613 (dev), 0.616 (ho-v2), 0.626 (ho-v1), 0.566 (v3) |
| activity segments p50/p90 | (derived on noise) | dev 3/8 · ho-v2 3/10 · ho-v1 3/8 · v3 4/8 |
| raw-vs-smoothed mean abs delta | — | 0.060–0.064 (max 0.11–0.14) |
| weak-margin band fraction of active frames (RMS in [0.25,0.35)×median) | — | 0.046–0.051 |

Mixed: speech_fraction p10/p50/p90 = dev 0.327/0.463/0.641 (min 0.245), ho-v2 0.332/0.485/0.640,
ho-v1 0.294/0.519/0.638, v3 0.337/0.542/0.677; all-zero/all-one = 0; none < 0.2.

Interpretation: on true audio the derived labels are no longer all-one; clean speech occupies
~80% of the utterance with ~3 activity segments; the 2 s lead/tail remain exact by construction;
the smoothing changes labels modestly (6% of frames on average) so weak speech is not being
wholesale erased by the label rule (band stats: ~5% of active frames sit close to the threshold).

## 4. Anomalies (complete list from the JSON)

- Clean lowest speech_fraction (dev): 8297-275154-0005 0.6127, 5694-64025-0008 0.6289,
  84-121123-0009 0.6369, 8297-275154-0009 0.6516, 5694-64025-0006 0.6517.
- No clean file below 0.5 (any corpus). No mixed file below 0.2.
- Degenerate all-one clean in rebuilt corpora: dev 1, ho-v2 0, ho-v1 1, v3 6 (flagged in manifest).

## 5. Honest limitations (must be carried in every results table)

- Labels are **heuristic derived energy-activity**, not human annotation and not word-level
  alignment. Boundary error of order ±1 frame (16 ms) + smoothing artefacts (≤0.06 mean delta).
- Music/noise-only GT is all-zero by dataset category (as before).
- No GT rule was changed to benefit a detector.
- Adequacy verdict: sufficient for comparative dev evaluation with the caveats above; any final
  acceptance claim must name the labels as heuristic.
