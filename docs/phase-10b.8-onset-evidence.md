# Phase 10B.8 — Second Onset Evidence Study (onset-local, causality-checked)

Artifacts: `analysis/benchmark/onset10b8_features.py`, `onset10b8_moddepth.py` (precheck+ruff
clean); `results-10b.8-onset-evidence/{onset-features.json, modulation-depth.json}`. All on
`prepared-v3-dev`; no classifier training (unsupervised analysis first per spec §4.4 — leakage
surface zero; recording-level paired stats used instead of folds).

## 1. Why onset-LOCAL (spec §4.3)

Whole-recording AUCs (10B.7) mix interior frames into the "onset" class and cannot answer whether
an onset MOMENT can be distinguished from a background MOMENT. Here every statistic is sampled at
GT onset frames vs matched negative populations (lead frames ≥ ONSET_T — exactly the frames that
cause F2 — and loud background interiors), per class and per weak/strong split.

## 2. Causal feature set (all history-only, zero added frame delay)

| feature | definition | history | extra delay |
|---|---|---|---|
| rise | logE[t] − median(logE[t−4:t]) | 4 frames (64 ms) | 0 |
| rel | logE[t] − p30(logE[t−30:t]) | 30 frames (480 ms) | 0 (floor warmup 30) |
| a1 | \|logE[t] − logE[t−1]\| | 1 | 0 |
| s16 | std(logE[t−16:t]) (syllabic-scale modulation depth) | 16 (256 ms) | 0 |
| ratio | s16 / s64 (modulation concentration) | 64 (1.02 s) | 0 |

No feature uses future audio; the offline study equals the streaming computation.

## 3. Results (onset-local AUCs, `onset-features.json` / `modulation-depth.json`)

| positive | negative | rise | rel | a1 | s16 | ratio |
|---|---|---:|---:|---:|---:|---:|
| clean onsets (n=303) | lead-noise ≥1M (24,037) | **0.977** | 0.844 | 0.973 | 0.842* | 0.437 |
| clean onsets | music interior ≥1M (1.32M) | **0.993** | 0.889 | 0.986 | 0.828* | 0.472 |
| clean onsets | noise interior (93k) | **0.993** | 0.893 | 0.978 | — | — |
| WEAK clean onsets (E<1M, n=196) | lead-noise | **0.973** | 0.799 | 0.964 | 0.815 | 0.440 |
| WEAK | music interior | **0.991** | 0.843 | 0.980 | 0.828 | 0.472 |
| WEAK | noise interior | **0.992** | 0.847 | 0.968 | — | — |
| mixed-noise onsets (1,232) | lead-noise | 0.594 | 0.545 | 0.635 | 0.621 | 0.449 |
| mixed-music onsets (1,232) | lead-music | 0.506 | 0.475 | 0.518 | 0.517 | 0.506 |
| speech interior | music interior | — | — | — | **0.878** | 0.472 |
| speech interior | noise interior | — | — | — | **0.905** | 0.401 |

(*s16 rows from modulation-depth.json; ratio = s16/s64.)

Population medians tell the mechanism: clean onset frames rise +5.4 nats over their own 4-frame
history (p10 +2.9) while loud background frames sit flat at ~0; **weak** onsets (energy 2.6e5,
0% ≥ 1M — invisible to the absolute threshold) still rise +4.8 nats → a rise gate CAN catch them.
Mixed-music onsets rise p50 −0.05 (identical to lead frames p50 −0.05) → no rise signal at all.

## 4. Interpretation (facts vs limits — spec §4.2/§6 discipline)

1. **rise / a1 are the strongest onset evidence found for clean + weak-clean speech vs loud
   backgrounds (AUC 0.96–0.99, causal, 0 delay, integer-testable).** They distinguish MOMENTS of
   speech starting from MOMENTS of flat loud music/noise — the exact F2/F1 pair. This is the
   recommended second dimension.
2. **mixed-noise moderate (0.59–0.64):** speech starts ON TOP of an already-active loud noise —
   some onset energy jumps survive; usable as soft evidence, not a hard gate.
3. **mixed-music ≈ 0.50 — NO signal, and the reason is CONSTRUCTIVE:** in this corpus the speech
   window is mixed INTO pre-scaled background (SNR normalization, `mix.gain`), so at the GT onset
   frame there is no level jump to detect — the background is already there at the same energy the
   speech brings to +SNR. F2 in mixed conditions is therefore partly an artifact of corpus
   construction (lead = raw background at full level; speech window = background attenuated to
   SNR): **no causal onset-frame feature can fix what is physically absent**. Honest conclusion:
   the rise gate attacks music/noise-only starts (F2 pure) + weak clean onsets (F1); the mixed
   pre-onset class needs either different evidence (periodicity over longer windows — s16 interior
   0.88 is recording-level) or the GT/lead redesign question (recorded for user; NOT applied).
4. **ratio (s16/s64) useless at onsets** (0.44–0.51) — modulation "concentration" doesn't spike at
   onsets; s16 LEVEL works because speech onsets are locally variable. Not carried as gate.
5. Stability: populations span 100 recordings/4 SNRs/2 backgrounds; AUCs computed on ≥24k negative
   samples; per-pair pos_n ≥ 196. No fold training → no leakage. ZCR kept passive only (already
   rejected as music gate; its interior AUCs 0.49–0.57 confirm).
6. GT caveat (spec §2.5/§5): "speech interior"/"lead" labels inherit the heuristic 0.25×median
   rule; onset-local AUC is relative to THOSE labels; human-labeled onset moments would shift
   absolute AUCs but the rise-vs-flat contrast is a level-domain fact, not a label artifact.

## 5. Design decision carried into the candidates

`RISE gate` = `E*256 >= median(last 4 pre-run energies) * 256*exp(rho)` (integer, causal,
implemented in `cand10b8_models.Vad8._rise_ok` — see model tests 4a/4b/4c proving: blocks slow
ramps, passes bursts, identical to frozen baseline when off). rho ∈ {0, 1, 2, 3} nats swept in
exploratory; combos RISE×{static, F1+H16}. Expected: kills music/noise-only F2 false starts
(lead frames are flat), preserves/catches weak onsets; NEUTRAL-TO-NEGATIVE on mixed-music onsets
(no signal + possible credit loss) — measured, not assumed, in the stage results.
