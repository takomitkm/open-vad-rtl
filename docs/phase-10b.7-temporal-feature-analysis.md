# Phase 10B.7 — Temporal / Structural Feature Analysis (v3-dev)

Data: `results-10b.7-feature-analysis/{feature-summary.json, features-per-recording.csv}`
(script `feat10b7_analysis.py`; precheck+ruff clean). Frame grid 16 ms; log-energy lpe=log1p(E);
d1 = |Δlpe| within contiguous population frames; envelope features per recording (detrended by
median, boxcar σ at 8/16/32 frames, autocorrelation peak lag 4–32, loud-run stats vs p20 floor).

## 1. Frame-level distributions (facts)

| population | n frames | lpe p10/p50/p90 | d1 p50/p90 | zcr p10/p50/p90 |
|---|---:|---|---|---|
| speech (clean, GT=1) | 29,657 | 11.10 / 14.64 / 16.46 | 0.42 / 1.95 | 6 / 18 / 107 |
| clean non-GT | 7,116 | — (very low; see 10B.5 p50 E=1.5k) | — | — |
| noise-only | 137,319 | (p50 lpe ≈ 15.2; E p50 4.1M) | ≈1.0 / — | 4 / 21 / 88 |
| music-only | 1,438,520 | (p50 lpe ≈ 17.0; E p50 24.2M) | ≈0.9 / — | 3 / 16 / 44 |

Frame-level AUC (subsampled Mann–Whitney, seed 10):
- speech vs music: lpe 0.171 (music LOUDER — confirms 10B.6 overlap; inverted for level gates),
  |d1| 0.629 (speech more frame-to-frame variation), zcr 0.573.
- speech vs noise: lpe 0.413, |d1| 0.548, zcr 0.489 (near-chance).
- mixed speech vs mixed background (noise20): lpe 0.590, |d1| 0.509 — weak at frame level.

## 2. Recording-level envelope features (where the real separation lives)

| cond | mod_sd8 p50 | mod_sd16 p50 | ac_peak p50 | frac_hi p50 | run_hi_p50 p50 | run_hi_cv p50 |
|---|---:|---:|---:|---:|---:|---:|
| clean | 2.72 | 2.30 | 0.857 | 0.744 | **15.5** | 0.81 |
| music-only | 1.87 | 1.79 | **0.983** | 0.575 | **4.0** | 1.34 |
| noise-only | 1.47 | 1.34 | 0.954 | 0.477 | **2.0** | 1.06 |
| music20/10/5/0 | 0.71–0.84 | 0.55–0.69 | 0.94 | 0.38–0.46 | 2.0–3.0 | 0.90 |
| noise20/10/5/0 | 1.14–1.51 | 0.96–1.36 | 0.96–0.97 | 0.44–0.57 | 2.0–3.0 | 0.99–1.14 |

Key facts:
1. **mod_sd8 clean-vs-music AUC (per-recording) = 0.815; clean-vs-noise 0.750** — envelope
   variability at the 8-frame (≈130 ms) syllabic scale separates classes at recording level even
   though per-frame features do not (speech_clean_vs_music frame lpe AUC 0.17 inverted, d1 0.63).
2. **run_hi_p50** (median length of loud-runs above floor+1 nat): clean 15.5 vs music 4 vs noise 2
   frames — but note this is confounded: music/noise floors p20 sit inside their loud mass; runs
   here are ISLANDS in the other direction. Direction consistent with 10B.6 (speech long blocks
   w/ pauses; background near-continuous loud).
3. **ac_peak**: music-only 0.983 > speech 0.857 — music is quasi-periodic at frame-envelope scale;
   usable as a music indicator at recording level (NOT frame level).
4. ZCR distributions re-confirm 10B.5/6: music LOW (p50 16), speech HIGH-TAIL (p90 107). High-ZCR
   as music indicator remains DEAD; recorded only.

## 3. Stability across recordings / conditions (spec §3.4)

- mod_sd8 per-recording p10/p50/p90: clean 2.05/2.72/3.94, music-only 1.08/1.87/2.87,
  noise-only 0.45/1.47/4.58 — the clean↔music overlap zone (music p90 2.87 > clean p10 2.05) is
  real but minority; medians differ 1.5×. Noise-only variance is HIGH (impulsive files reach
  clean-like mod_sd8 → modulation gate must never FORCE activation on noise, only veto).
- Mixed conditions inherit background envelope (music-mixed mod_sd8 0.71–0.84 far below clean 2.72)
  — within-file modulation contrast of speech ON background is smaller than the pure-class gap;
  a gate threshold tuned on clean vs pure-music would be too strict for music-mixed speech frames.
  (Honest caveat; M4 tuning must watch mixed in-window rates.)

## 4. Falsifiable-vs-artefact checks (spec §4 M4 discipline)

- Construction artefacts flagged: frac_hi/run_hi definitions depend on the p20 floor — for
  music-only (dense loud), p20 floor is high → runs shrink mechanically; the DIRECTION of the
  clean-vs-music run gap is robust (15.5 vs 4) but absolute values are data-construction-dependent.
- Mixed speech/bg share the same files; lpe AUC 0.59 at frame level is an UPPER bound (labels
  heuristic) — not evidence a frame-level classifier would generalise.
- Only recording-level envelope stats + ac_peak carry cross-file, cross-condition consistency
  (§2/§3); they are the honest inputs to the M4 design decision in the mechanism phase.

## 5. What this buys the candidate phase

M1 (adaptive floor) is justified by the level facts (lpe inversion: level alone useless, but
level RELATIVE to a tracked floor is exactly what §1 shows: speech sits at p50 14.6 vs its own
clean-floor; background sits near its own floor continuously).
M4 modulation gate is justified ONLY as a recording-level-informed veto with a permissive
threshold (mod_sd8 AUC 0.815) — frame-level AUC 0.63 says do not expect big per-frame effects;
the confirmation stage measures whether it actually helps or only hurts.
