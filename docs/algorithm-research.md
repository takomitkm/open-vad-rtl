# Algorithm Research — Phase 6

Date: 2026-12-23. This phase studied candidate VAD features and decision rules offline in
Python, using the Phase 5 corpus (LibriSpeech dev-clean speech; MUSAN music non-speech; mixed
speech+music at 20/10/5/0 dB). No RTL was written in this phase.

## Corpus and split discipline

- Dev split only for feature inspection and threshold tuning: 44 clean utterances, 106 MUSAN
  music files, 176 mixed speech+music recordings (326 total).
- Test split (36 clean, 94 music, 144 mixed) was held out; the frozen candidate was evaluated
  on it exactly once after parameter freeze.
- Known limitation: only MUSAN `music` was available as a non-speech source; MUSAN `noise` and
  `speech` were still downloading (archive order music→speech→noise). Conclusions about noise
  conditions are deferred.

## Feature measurements on DEV (per-frame unless stated)

| Feature | Clean speech (p10/p50/p90) | Music-only (p10/p50/p90) | Observation |
|---|---|---|---|
| Energy E = (Σx²)>>8 | 74.8M / 351.1M / 385.3M | 330.4M / 357.4M / 383.9M | heavily overlapping; energy alone cannot reject loud music |
| Zero-crossing count per 256-sample frame | 30 / 122 / 137 | 116 / 128 / 139 | frame overlap large, but **smoothed** per-recording mean differs: clean 79.5/103.6/111.7 vs music 123.3/126.8/128.3 |
| Energy std/mean (per recording) | 0.117 / 0.341 / 0.692 | 0.063 / 0.108 / 0.173 | speech is more modulated; music is steady |
| Fraction frames < 0.25·mean energy | 0.000 / 0.097 / 0.307 | 0.000 / 0.008 / 0.026 | speech has more low-energy dips |
| Spectral band ratios / flatness / centroid (FFT) | bands overlap heavily; flatness 0.082/0.536/0.607 vs 0.497/0.559/0.615; centroid ~3.8k vs ~4.0k | — | not discriminative on this corpus |

Conclusion: the strongest simple discriminator on this corpus is the **smoothed zero-crossing
rate** (music is high-ZCR and steady; speech has lower ZCR and higher temporal modulation).
Raw per-frame ZCR gating is too brittle (resets confirmation counters on isolated frames), so
an exponential moving average of ZCR is used.

## Candidate rules evaluated on DEV

All candidates share the Phase 3 hysteresis/confirmation FSM (ONSET_FRAMES=3, OFFSET_FRAMES=5,
onset `>=`, offset `<`) and 16 ms frames.

1. **Energy-only baseline** (Phase 3): E thresholds only.
   - dev: clean F1 0.9946; music FPR 0.9932 (223,476 FA/h); mixed F1 0.6228.
2. **Raw ZCR gate** (`E >= onset && zcr <= zmax`, quiet on `zcr > zmax`):
   - best grid: clean F1 ~0.60, music FPR ~0.038 — too many speech frames rejected; rejected.
3. **Adaptive noise-floor ratio** (bounded attack/release EMA, `E > nf*ratio`):
   - dev: clean F1 0.67–0.80, music FPR 0.38–0.43 — improves music rejection but hurts clean recall; rejected as primary.
4. **Energy modulation gate** (EMA energy, `|E-ema| <= ema/8`):
   - alone does not reject music (steady condition true too often); helps only when combined.
5. **Smoothed-ZCR + modulation gate + energy hysteresis (selected)**:
   - zcr EMA Q8 with shift 6; energy EMA Q8 with shift 6; `steady = |E - eema| <= eema >> 3`;
     `music_like = (zcr_ema > zcr_max) and steady`; music_like forces quiet.
   - DEV tuning grid (zcr_max ∈ {118,122,125}, mod_shift ∈ {3,4}), objective `clean_F1 - music_FPR`:
     - zcr_max=118, mod_shift=3: clean F1 0.9467, music FPR 0.0569, score 0.8898
     - zcr_max=122, mod_shift=3: clean F1 0.9787, music FPR 0.0714, score **0.9073** (frozen)
     - zcr_max=125, mod_shift=3: clean F1 0.9917, music FPR 0.0995, score 0.8922
     - mod_shift=4 variants: music FPR 0.20–0.24 (worse)
   - Frozen parameters: onset=1,000,000; offset=250,000; zcr_max=122; mod_shift=3; ema_shift=6;
     onset_frames=3; offset_frames=5.

## Ablation on DEV (sign-bit ZCR features)

| Variant | Clean F1 | Music FPR | Music FA/h | Mixed F1 |
|---|---:|---:|---:|---:|
| Energy-only baseline | 0.9946 | 0.9932 | 223,476 | 0.6228 |
| + ZCR gate | 0.9769 | 0.0707 | 15,897 | 0.5236 |
| + modulation gate | 0.9946 | 0.9932 | 223,476 | 0.6228 |
| + ZCR + modulation (frozen) | 0.9787 | 0.0714 | 16,074 | 0.5600 |

The ZCR gate delivers the music rejection; the modulation gate adds a modest mixed-speech
recovery at small clean/music cost.

## Held-out TEST results (frozen candidate vs baseline)

| Condition | Detector | F1 | Recall | Precision | FPR | FA/hour |
|---|---|---:|---:|---:|---:|---:|
| clean | pcm-default | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 |
| clean | candidate-fixed | 0.9912 | 0.9841 | 1.0 | 0.0 | 0.0 |
| music-only | pcm-default | 0.0 | 0.0 | 0.0 | 0.9911 | 222,986 |
| music-only | candidate-fixed | 0.0 | 0.0 | 0.0 | 0.0784 | 17,637 |
| music20 | pcm-default | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 |
| music20 | candidate-fixed | 0.9912 | 0.9842 | 1.0 | 0.0 | 0.0 |
| music10 | pcm-default | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 |
| music10 | candidate-fixed | 0.9881 | 0.9789 | 1.0 | 0.0 | 0.0 |
| music5 | pcm-default | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 |
| music5 | candidate-fixed | 0.9773 | 0.9619 | 1.0 | 0.0 | 0.0 |
| music0 | pcm-default | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 |
| music0 | candidate-fixed | 0.8705 | 0.8101 | 1.0 | 0.0 | 0.0 |

Trade-off summary on held-out data: music-only false-positive rate drops from 0.9911 to
0.0784 (about 12.6× fewer false alarms/hour), while clean F1 drops 0.0053 (recall 0.9931 →
0.9841) and 0 dB speech+music F1 drops to 0.8705 (music dominates; the gate rejects it).
At 5/10/20 dB the candidate stays within 0.002–0.019 F1 of the baseline.

## Fixed-point model and bit-exactness

`model/candidate_vad.py` implements the selected rule with explicit integer state:

- `energy`: 31-bit unsigned; `zcr`: 8-bit; `zema_q8`: 17-bit Q8; `eema_q8`: 40-bit Q8.
- EMA update: `x += (target - x) >> 6` (arithmetic shift, floor).
- `steady = |energy - (eema_q8>>8)| <= ((eema_q8>>8) >> 3)`.
- `music_like = (zema_q8 > zcr_max*256) and steady`.
- FSM state/counters identical to Phase 3.

The vectorized predictor used in `run_candidates.py` was checked against
`CandidateVad.process_frame` frame-by-frame on 2,027 frames: bit-exact (0 mismatches).
All widths are asserted; worst-case energy 2^31-1 fits; Q8 values fit their declared widths.
No floating point is used in the fixed model.

## Operations / estimated RTL complexity

Per 256-sample frame:
- energy: 256 signed 16×16 squarings (same as baseline) + 39-bit accumulate;
- ZCR: 255 sign-bit comparisons + 8-bit incrementer;
- two EMAs: 1 add + 1 arithmetic shift each (17-bit and 40-bit);
- steady check: one 31-bit subtract/abs + compare with shift (no multiplier);
- music_like: one 17-bit compare + AND;
- FSM: same as baseline.

Additional state: zcr_ema (17 bits) + eema_ema (40 bits) + zcr counter (8 bits) = ~65 bits
of new registers, no memory. Estimated added logic: small (~100 generic cells, to be measured
in Phase 7); no multipliers beyond the baseline squarer.

## Reproduction

```bash
export LD_LIBRARY_PATH=~/workspace/_openvad_mig/python312/lib
cd ~/workspace/open-vad-rtl
tools/venv/bin/python analysis/benchmark/research/explore_candidates.py
tools/venv/bin/python analysis/benchmark/research/ablation.py
tools/venv/bin/python analysis/benchmark/run_candidates.py
```

Logs/artifacts: `analysis/benchmark/research/explore-dev.txt`,
`analysis/benchmark/research/ablation-dev.txt`, `analysis/benchmark/results/candidate-*.csv/json`.
