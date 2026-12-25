# Phase 10B.1 — MUSAN Evaluation Integrity Audit (Part A)

Date: 2026-12-23. Independent audit of the evaluation implementation, not only final CSVs.
No VAD algorithm, threshold, dataset, or split was changed. Historical results in
`analysis/benchmark/results/` and `results-full/` are preserved untouched; the corrected
event-level metrics are new artifacts under `analysis/benchmark/results-audit/`.

## Source files audited

- `analysis/datasets/prepare_corpus.py` (preprocessing, mixing, ground truth, manifest)
- `analysis/benchmark/run_benchmark.py` (`metrics`, `latency_metrics`, `webrtc_predict`, `model_predict`)
- `analysis/benchmark/run_benchmark_full.py` (full-MUSAN addendum detectors)
- `analysis/benchmark/run_candidates.py` (vectorized candidate, `features_signbit`)
- `model/pcm_vad_model.py`, `model/candidate_vad.py`
- New (additive): `analysis/benchmark/event_metrics.py`, `run_audit_eval.py`, `test_event_metrics.py`

## Confirmed metric definitions and the one real bug

`run_benchmark.metrics()` computes, per recording:

```
tp/fp/fn/tn = frame counts of (pred & gt), (pred & ~gt), (~pred & gt), (~pred & ~gt)
precision = tp/(tp+fp); recall = tp/(tp+fn); f1 = harmonic mean
fpr  = fp/(fp+tn)                 # frame-level false-positive rate
false_alarms_per_hour = fp * 3600 / seconds   # <<< FP FRAMES per wall-hour
seconds = n_frames * 256 / 16000
```

### Q1 — Is noise-only FPR frame-level or actual speech-start events?
**Frame-level.** `fpr = fp/(fp+tn)` counts 16 ms frames, not speech-start events. It is a
valid frame-level FPR, but it is NOT an event/activation rate.

### Q2 — Is FA/hour using the correct denominator?
Partly. The denominator (`seconds = n*256/16000`) is the correct evaluated wall-time, but the
**numerator is `fp` (false-positive FRAMES), not false events**. A sustained false activation
of one 3.2 s segment (200 frames) is charged 200×3600/3.2 = 225,000 "alarms/hour" while it is
ONE false speech-start event. Confirmed by `test_event_metrics.py` ("frame vs event FA/h differ").

### Q3 — Are continuously active FP frames miscounted as multiple activations?
**YES — the real bug/limitation.** A single continuous false-positive run of N frames
contributes N to `false_alarms_per_hour`. Test-split noise-only:
- frame-level: 188,977 FP frames → **220,405 frame-FA/h**
- event-level: 93 predicted segments → **108.47 event-FA/h** (~2000× difference).

The historical `false_alarms_per_hour_mean` is a frame-occupancy rate, not a false-activation
rate, and overstates the product-relevant count by ~3 orders of magnitude.

### Q4 — Are speech and non-speech intervals properly represented in mixed recordings?
**NO — significant limitation.** `prepare_corpus` derives mixed ground truth from
`ground_truth_speech(x)` of the CLEAN utterance, RMS-floor-gated (SILENCE_RMS=20). Measured:
clean and ALL mixed (noise20/10/5/0, music20/10/5/0) conditions have `speech_fraction = 1.000`
and median 1 speech segment per recording (no non-speech gaps). LibriSpeech read utterances
rarely dip below the floor, so mixed files are effectively "all speech." Consequence: mixed
metrics measure recall only; they cannot produce precision/FPR/false-activation evidence because
there are no non-speech frames in the truth. Documented, not fixed (fixing needs word-level
timestamps/pause labeling — a dataset change out of audit scope).

### Q5 — Why is baseline F1 exactly 0.9965 at all four SNR levels?
Two reinforcing causes: (a) mixed ground truth is all-speech (Q4), so an "always active"
detector scores precision 1.0; (b) baseline onset `1,000,000` LSB² (=1000²×256>>8) is far below
the utterance energy (p50 ≈ 3.5e8), so every speech frame stays above onset and the 3-frame
confirmation triggers identically. 0.9965 = recall of near-uniform-speech frames minus the
few confirmation-delay frames at file start; it repeats across SNR because noise at these
levels does not push frames below onset. Corpus/labeling artifact, not SNR invariance.

### Q6 — Why does WebRTC have 96.31% noise-only FPR?
Consistent with published behavior: WebRTC VAD targets telephony speech against communication
noise and marks broadband environmental noise as speech unless aggressive modes + level
filtering reject it. With all-non-speech (0 truth) noise files, every active frame is FP →
high FPR. Genuine algorithmic limitation on this corpus, not a bug. (WebRTC was run correctly
at 16 kHz / 30 ms — see Q7.)

### Q7 — Are WebRTC frames configured with supported sample rates and durations?
**YES.** `webrtcvad.Vad.is_speech(bytes, 16000)` with 30 ms windows = 480 samples = 960 bytes.
WebRTC VAD supports {8000,16000,32000,48000} Hz and frames {10,20,30} ms; 16 kHz @ 30 ms is
valid. Byte math verified: `ws=(start+k*160)*2`, `we=ws+960` (10 ms hop = 160 samples = 320
bytes). Majority-vote resample 30 ms→16 ms grid is an explicit adapter (evaluation-protocol.md),
not frame-identical.

### Q8 — Are resampling/channel conversions consistent between detectors?
**YES.** All sources are already 16 kHz mono FLAC/WAV (asserted in `load_mono16k`); no
resampling is performed for any detector, so all three share identical samples and grid.
soundfile int32 left-alignment normalized (÷256 if max>32768). No channel conversion needed.

### Q9 — Is VAD output latency accounted for when aligning predictions and ground truth?
**Partially / asymmetric.** Frame classification aligns pred[i]↔gt[i] 1:1 (no latency shift).
The baseline FSM onset latency = (ONSET_FRAMES−1 + 1) ≈ 2 frames = 32 ms (measured
onset_latency ≈ 32 ms for pcm-default). Because mixed truth is all-speech with no real onset
edge, onset/offset latency on mixed conditions is not meaningful; only clean start-of-file onset
is. Frame-level F1 does not shift the grid, so a 32 ms confirmation delay would lower recall on
real onset/offset transitions — invisible here due to Q4.

### Q10 — Are event metrics confused with frame classification metrics?
**YES — headline finding.** The old `false_alarms_per_hour` and the framing of "noise-only FPR
~0.96" mix frame-occupancy with what a product cares about (independent false speech-start
activations per hour). Both are now reported explicitly and separately (table below).

## Corrected separated metrics (test split, original data, frozen detectors)

| Condition | Detector | Frame F1 | Frame FPR | FP-frame-frac | Frame FA/h | FP events | Event FA/h | Event P | Event R |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | pcm-default | 0.9965 | 0.0 | 0.0 | 0.0 | 0 | 0.0 | 1.0 | 1.0 |
| clean | candidate-fixed | 0.9912 | 0.0 | 0.0 | 0.0 | 0 | 0.0 | 1.0 | 1.0 |
| clean | webrtc-agg2 | 0.9983 | 0.0 | 0.0 | 0.0 | 0 | 0.0 | 1.0 | 1.0 |
| noise-only | pcm-default | 0.0 | 0.9617 | 0.9617 | 220,405 | 93 | 108.47 | 0.0 | 0.0 |
| noise-only | candidate-fixed | 0.0 | 0.5119 | 0.5119 | 71,924 | 122 | 142.29 | 0.0 | 0.0 |
| noise-only | webrtc-agg2 | 0.0 | 0.9631 | 0.9631 | 220,027 | 122 | 142.29 | 0.0 | 0.0 |
| music-only | pcm-default | 0.0 | 0.9911 | 0.9911 | 223,148 | 104 | 16.86 | 0.0 | 0.0 |
| music-only | candidate-fixed | 0.0 | 0.0784 | 0.0784 | 16,936 | 544 | 88.19 | 0.0 | 0.0 |

Per-recording confusion + event metrics: `analysis/benchmark/results-audit/per-recording.csv`,
aggregate `summary.csv`/`summary.json`.

## Interpretation correction

- **Noise-only:** frame FPR makes all three detectors look bad (0.51–0.96), but the
  product-relevant false-activation rate is 108–142 events/hour, and the advanced candidate
  does NOT beat baseline on noise events (142 vs 108 — slightly worse on noise-only events even
  though its frame FPR is lower, because it fragments noise into more, shorter activations).
  This revises the Phase 6/10B narrative: the advanced candidate's frame-level noise advantage
  does not translate to an event-level improvement on this corpus.
- **Frame vs event caution:** "baseline music FA/h 223k" is a frame-occupancy artifact of a
  single continuous misfire; on an event basis baseline produces ~17 false events/h on music
  because it never turns off (1 giant segment/file). The event metric alone also has an edge
  case (never-turn-off detector = 1 event). Both views plus FP-frame-fraction are needed
  together — which is why they are reported side by side, not merged.

## Regression test

`test_event_metrics.py` (8 checks, all pass) locks: sustained single FA = 1 event (not N),
event FA/hour math, frame-vs-event divergence factor, perfect-event and disjoint-false-start cases.
Run: `tools/venv/bin/python analysis/benchmark/test_event_metrics.py` → exit 0.

## What was NOT changed

No thresholds re-tuned, no dataset/split altered, no detector modified, historical results kept.
Only additive code: `event_metrics.py` + `run_audit_eval.py` + `test_event_metrics.py`.
