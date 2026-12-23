# Evaluation Protocol — Phase 5 baseline

## Goal

Establish an honest, reproducible baseline of the existing PCM VAD (frame energy + hysteresis
FSM, exactly the Phase 3 algorithm and fixed-point semantics) against real audio, alongside a
WebRTC VAD software reference.

## Time grids and honest alignment

- Hardware/`PcmVadModel` frame: **FRAME_LEN = 256 samples at 16 kHz** (the LibriSpeech/MUSAN
  native rate) = **16 ms**, stride 16 ms, no overlap.
- WebRTC VAD operates on 10/20/30 ms frames internally. We run it at **30 ms** (its most
  stable mode) with a 10 ms hop, producing one decision per 10 ms window.
- **Common evaluation grid:** 16 ms. WebRTC decisions are resampled onto the common grid by
  majority vote of the 10 ms decisions covering each 16 ms interval. This is an explicit,
  documented adapter; we do NOT claim frame-identical comparison, and we do not change the
  hardware profile.
- Ground truth is mapped to the same 16 ms grid. A frame is speech if the fraction of the
  frame's samples covered by annotated speech is >= 50% (majority overlap, tolerance ±0 ms
  since the grid aligns to the sample axis exactly).

## Ground truth construction

- **LibriSpeech (speech positives):** each utterance file is contiguous read speech. Frames
  are labeled speech except frames whose RMS is below `SILENCE_RMS = 20` LSB (documented
  digital-silence floor; verified empirically against leading/trailing silence in the FLAC
  files). Intra-utterance pauses below that floor are labeled silence; anything above it is
  labeled speech. This is an approximation stated openly — LibriSpeech has no word-level
  timestamp annotations in the base package.
- **MUSAN noise + music (non-speech negatives):** all frames labeled non-speech for the full
  file duration.
- **MUSAN free-sound speech (positives, license CC BY 4.0):** all frames labeled speech.
- **Mixed conditions:** LibriSpeech utterances mixed with MUSAN noise/music at
  SNR ∈ {20, 10, 5, 0} dB (documented deterministic mixing: power measured on the speech
  frame region, additive float mixing, then hard clamp/round back to int16 with clipping
  counted and reported; no silent clipping).

## Conditions (per-recording, then aggregate)

| Condition | Speech source | Noise source | SNR |
|---|---|---|---|
| clean | LibriSpeech dev-clean | none | ∞ |
| noise20 | LibriSpeech dev-clean | MUSAN noise | 20 dB |
| noise10 | LibriSpeech dev-clean | MUSAN noise | 10 dB |
| noise5 | LibriSpeech dev-clean | MUSAN noise | 5 dB |
| noise0 | LibriSpeech dev-clean | MUSAN noise | 0 dB |
| music20 / music10 / music5 | LibriSpeech dev-clean | MUSAN music | 20/10/5 dB |
| noise-only | none | MUSAN noise | — |
| music-only | none | MUSAN music | — |

## Detector configurations under test

1. **`pcm_vad_model` (Phase 3 golden model, bit-exact fixed point):** FRAME_LEN=256 @ 16 kHz,
   ONSET/OFFSET confirmation 3/5, thresholds `onset=1_000_000`, `offset=250_000` (defaults),
   plus a dev-tuned threshold pair chosen on the development split only.
2. **WebRTC VAD (software reference):** `webrtcvad-wheels 2.0.14` (py-webrtcvad, MIT license,
   wraps the BSD-licensed WebRTC VAD C implementation; versions recorded in the report).
   Aggressiveness 2 (default midpoint) and 3 (least false positives), documented separately.
3. **Simple energy baseline variant (1 of):** single-threshold energy detector with the same
  16 ms grid, no hysteresis — included only to quantify what the hysteresis/confirmation FSM adds.

## Metrics (defined mathematically)

Frame = one 16 ms interval on the common grid. `P` = predicted speech, `G` = ground-truth
speech. All metrics are per-recording first, then aggregated (mean over recordings, plus
95% normal-approximation CI over recordings).

- **Precision** = TP / (TP + FP), 0 when denominator 0.
- **Recall** = TP / (TP + FN), 0 when denominator 0.
- **F1** = harmonic mean of precision and recall.
- **False-negative rate (missed speech)** = FN / (TP + FN).
- **False-positive rate** = FP / (FP + TN) over non-speech ground-truth frames.
- **False alarms per hour** = FP_count × 3600 / total_seconds, where FP_count counts
  non-speech frames predicted speech.
- **Onset latency** = (time of first P-frame of a predicted speech segment) − (time of first
  G-frame of the overlapping ground-truth segment), averaged over matched segments (a segment
  matches if overlap ≥ 50% of the shorter segment). Reported in ms.
- **Offset latency** = (time of last P-frame) − (time of last G-frame) for matched segments,
  in ms (positive = detector lags).
- **Clipped speech** = duration of ground-truth speech frames not covered by any predicted
  speech segment, in ms and as % of total speech duration.
- **Performance by noise type and SNR:** the metric tables above are produced per condition
  and never collapsed into one aggregate score without the per-condition breakdown.

## Splits (leakage policy)

- LibriSpeech dev-clean has 40 speakers. **Dev split: 20 speakers, test split: the other 20
  speakers**, split by speaker id hash (sorted list, alternating assignment by `hash % 2` with
  a fixed salt). No speaker and no recording appears in both splits. MUSAN noise/music files
  are split by file (half dev, half test, alternating by sorted filename hash).
- **Threshold tuning happens only on the dev split.** The tuned configuration is then frozen,
  and the test split is evaluated exactly once with the frozen parameters. The test manifest
  (file list + SHA-256 of each prepared PCM array) is written before any test-split evaluation.

## Reproducibility

- Deterministic resampling (none needed: sources are already 16 kHz mono), deterministic
  mixing (numpy RNG seeded per-recording with a seed derived from the recording id hash).
- Every prepared PCM file gets a SHA-256 recorded in `analysis/datasets/manifest-*.jsonl`.
- The full pipeline reruns from `analysis/datasets/prepare_corpus.py` to
  `analysis/benchmark/run_benchmark.py` with no manual steps.

## Statistical honesty

The corpus is a small subset (tens of minutes, not hours). All CIs are wide; conclusions are
stated as directional observations on this subset, not as universal performance claims.
