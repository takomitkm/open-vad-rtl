# Phase 10B.3 — Held-out Ground-Truth Quality Audit (`prepared-final`)

Method: same audit as Phase 10B.2 (`audit_final_testset.py`, repo `analysis/datasets/`),
with added checks on the heuristic's edge behavior per spec §5. Result: **AUDIT_RESULT=PASS**
(run 2026-12-25; all numbers below are from that run).

## 1. Label kinds (truth declared honestly)

- Clean speech: **heuristic derived activity** — active iff frame RMS ≥ 0.25 × median frame RMS,
  then gap-fill ≤5 frames, min-run ≥3 frames. This is an energy heuristic, **NOT human or
  forced-alignment annotation**. No independent alignment evidence exists for this corpus.
- Music/noise-only: all-zero by dataset semantics (MUSAN categories) — as trustworthy as MUSAN's
  own labeling; single-clip false-speech risk (e.g. music with speech samples) is a known
  limitation, kept identical to v2 for comparability.
- Mixed: **constructive** — lead/tail regions all-zero by construction (125 frames verified =
  2.000 s), speech window carries the derived labels. Boundary labels are exact; interior labels
  are heuristic.

## 2. Composition reported (spec §4.3)

| condition | recordings | speakers | total s |
|---|---|---|---|
| clean | 80 | 20 | 648.0 |
| music-only | 100 | n/a | 25,455.3 |
| noise-only | 99 | n/a | 2,875.9 |
| music{20,10,5,0} | 80 each | 20 | 968.0 each |
| noise{20,10,5,0} | 80 each | 20 | 968.0 each |

Shortfall declared, not padded: noise-only landed 99/100 (one fresh stem <10 frames skipped).

## 3. Heuristic boundary scrutiny (spec §5 items 1–6)

- **Weak speech mislabeled non-speech?** Smoothing delta |raw−smoothed|: mean 0.0110, max 0.0567;
  only 3/80 files exceed 0.05 → short weak runs cleared by the min-run filter are bounded and listed.
- **Background noise mislabeled speech?** Median-based normalization makes absolute noise floor
  irrelevant; lowest clean speech_fraction is 0.7154 (`84-121123-0000`) — no file approaches a
  noise-dominated (≈0) profile, i.e. labels did not flip quiet speech to non-speech wholesale.
- **Speech onset/offset boundaries:** the 0.25×median rule has ±frame (16 ms) quantization by design;
  the event matcher's 320/500 ms tolerances (frozen in the protocol) dominate this error — bounded.
- **2 s pure-noise lead/tail:** B1/B2 checks — 640/640 mixed files have all-zero lead and tail label
  regions, zero violations.
- **Short speech / short silence / continuous speech:** degenerate all-one clean = 52/80 (65%),
  consistent with v2 (58/80) and with tightly-segmented LibriSpeech chapters (E-check: p50 both
  1.000). Continuous-speech files are the expected regime; their event GT = one event, which the
  matcher handles; flagged in manifest via `label_flags`.

## 4. Anomaly list (top, from F-check)

Lowest speech_fraction clean: 84-121123-0000 (0.715), 5694-64025-0001 (0.771),
7850-111771-0003 (0.780), 7976-105575-0002 (0.816), 7976-105575-0001 (0.817).
None degenerate; all above 0.7 → plausible for read-speech chapters.

## 5. Verdict

Derived labels are a **documented heuristic ground truth**. Constructive boundaries are exact.
No result from this corpus may be described as scored against human annotation. For the final
acceptance numbers, the mixed conditions (where the 2 s true-silence boundaries anchor event
metrics) carry the most defensible GT; clean-condition event recall inherits heuristic boundary
uncertainty (±1 frame + smoothing), stated wherever used.
