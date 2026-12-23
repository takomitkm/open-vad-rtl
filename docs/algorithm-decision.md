# Algorithm Decision — Phase 6

## Decision

Select the **smoothed-ZCR + energy-modulation-gated energy VAD** (implemented in
`model/candidate_vad.py`) as the Phase 6 candidate architecture for Phase 7 RTL exploration.

Parameters frozen on the DEV split only:

| Parameter | Value | Notes |
|---|---:|---|
| FRAME_LEN | 256 samples (16 ms @ 16 kHz) | unchanged hardware frame |
| ONSET_THRESH | 1,000,000 | unchanged Phase 3 energy threshold |
| OFFSET_THRESH | 250,000 | unchanged |
| ONSET_FRAMES / OFFSET_FRAMES | 3 / 5 | unchanged hysteresis confirmation |
| ZCR_MAX | 122 | smoothed-ZCR gate threshold (0..255) |
| EMA_SHIFT | 6 | zcr and energy EMA time constant (64 frames ≈ 1 s) |
| MOD_SHIFT | 3 | steady band = ±1/8 of energy EMA |

## Why this candidate

- On the held-out TEST split it cuts music-only false alarms from ~223k/hour to ~17.6k/hour
  (FPR 0.9911 → 0.0784, 12.6× reduction) while keeping clean-speech F1 at 0.9912
  (baseline 0.9965) and 20 dB speech+music F1 at 0.9912.
- It is cheap in hardware: only two small EMAs, one 8-bit ZCR counter, one compare; no new
  multipliers, no memory, ~65 bits of new state.
- The feature analysis showed simple spectral bands/flatness/centroid do not separate speech
  from music on this corpus; ZCR smoothness + energy modulation do.

## Trade-offs (honest)

- Clean-speech F1 drops 0.0053 (recall 0.9931 → 0.9841); 0 dB speech+music F1 drops to 0.8705
  because the gate rejects music-like (high-ZCR, steady) material, and at 0 dB music dominates
  the frame. At 5/10/20 dB the drop is 0.019/0.008/0.005 F1.
- The tuning objective (`clean_F1 - music_FPR`) and thresholds are tuned on a small dev split
  (44 clean utterances, 106 music files). This is a directional trade-off, not a universal
  performance claim.
- Only MUSAN music was available as non-speech during Phase 6; noise (and speech) subsets were
  still downloading. The candidate must be re-evaluated when MUSAN noise is available before
  committing to RTL.
- No RTL was written in Phase 6. The Phase 3 baseline RTL remains unchanged and is still the
  comparison point.

## Alternatives considered and rejected

1. **Energy-only baseline** — keeps 0.9965 clean F1 but flags 99% of music as speech; not
   acceptable as the only detector.
2. **Raw per-frame ZCR gate** — clean F1 collapses to ~0.60; rejected.
3. **Adaptive noise-floor ratio** — cuts music FPR to ~0.4 but clean F1 falls to 0.67–0.80;
   rejected as primary; may be revisited with noise data.
4. **Spectral band ratios / flatness / centroid** — no useful separation on this corpus.
5. **Goertzel / multi-band filterbank** — not justified by the measured feature separation;
   deferred (would add multipliers and control complexity).

## Numeric bounds and state semantics

See `model/candidate_vad.py` docstring and `docs/algorithm-research.md`:
- energy 31-bit unsigned (max 2^31-1); zcr 8-bit; zema_q8 17-bit; eema_q8 40-bit;
- EMA updates use arithmetic right shift by 6;
- steady check uses integer abs/compare against `eema >> 3`;
- music_like = zcr gate AND steady; forces quiet (resets onset, advances quiet counter);
- FSM/counters/event semantics identical to Phase 3.

Bit-exactness: vectorized predictor matches `CandidateVad.process_frame` on 2,027 frames
(0 mismatches).

## Known limitations / next steps

- Re-evaluate with MUSAN noise (and speech) when the archive download completes.
- Validate against a larger speaker/test set before Phase 7 RTL sign-off.
- If Phase 7 implements this candidate, measure generic cell delta vs Phase 3 (2129 cloud /
  2148 local 4.2) and confirm no new multipliers beyond the baseline squarer.
- Consider a product-level decision if the low-SNR speech+music recall drop is unacceptable;
  the baseline energy VAD remains available as the simpler fallback.
