# Phase 10B.2 — Sampling-Rate Decision Preparation (SAMP-1)

Date: 2026-12-25. Prepared for a user decision; this phase did NOT change RTL, models,
parameters, or evaluation configuration. Facts below are (a) computed from definitions,
(b) measured from the corpus, or (c) hypotheses — labeled accordingly.

## 1. Computed comparison table (definitions; exact)

| Item | 8 kHz | 16 kHz | Basis |
|---|---|---|---|
| Nyquist frequency | 4 kHz | 8 kHz | computed |
| Speech band coverage | covers F0 (85–350 Hz), formants F1–F3 (≈270–2200/2290–3710 Hz incl. many female), fricatives partially to 4 kHz; loses 4–8 kHz fricative/harmonic detail (present in part of female/child sibilants) | full 0–8 kHz band | fact (acoustic literature) + inference on impact |
| Frame @256 samples | 32.0 ms | 16.0 ms | computed |
| Onset confirmation (3 frames) | 96 ms | 48 ms | computed |
| Offset confirmation (5 frames) | 160 ms | 80 ms | computed |
| EMA time constant (shift 6 = 64 frames) | ~2.05 s | ~1.02 s | computed — **semantics change**: same shift means 2× slower adaptation in seconds at 8 kHz |
| PCM throughput (16-bit mono) | 128 kbit/s | 256 kbit/s | computed |
| Host pre-roll buffer (300 ms) | 4.8 KB | 9.6 KB | computed |
| Host post-roll buffer (200 ms) | 3.2 KB | 6.4 KB | computed |
| 10 s utterance buffer | 160 KB | 320 KB | computed |
| PDM 1.024 MHz / R=128 | 8 kHz PCM | — | exact (976.56 ns) |
| PDM 2.048 MHz / R=128 | — | 16 kHz PCM | exact (488.28 ns) |
| PDM 1.024 MHz / R=64 | — | 16 kHz PCM | exact |
| PDM 2.048 MHz / R=256 | 8 kHz PCM | — | exact (R is power-of-two ≥32, legal) |
| Area / power | no direct ASIC measurement yet; both RTLs are sample-count driven (256/frame), so datapath size is rate-independent. Clock energy: running the VAD at the slower accepted cadence — see §4 | hypothesis until remeasured |

## 2. Measured parameter behavior at 8 kHz (`samp_experiment.py`, dev-split audio, 4 kHz
low-pass + 2:1 decimation, identical 256-sample frames)

**Fact (measured 2026-12-25):**

| Feature | 16 kHz p10/p50/p90 | 8 kHz p10/p50/p90 | Effect of naive param reuse |
|---|---|---|---|
| ZCR count (clean) | 25 / 120 / 135 | 37 / 120 / 133 | median unchanged; p10 rises (fewer low-ZCR frames) |
| ZCR count (music) | 116 / 127 / 138 | 114 / 125 / 135 | nearly unchanged |
| ZCR count (noise) | 69 / 126 / 137 | 93 / 124 / 136 | p10 rises |
| Energy p50 (clean) | 3.5e8 | 1.75e8 | ~2× lower (0.25×median relative rule keeps behavior) |
| Frames with ZCR > zcr_max=122: clean | 44.3% | 41.0% | gate fires slightly less often on speech (marginally safer) |
| Frames with ZCR > zcr_max=122: music | 71.7% | 61.2% | gate fires less often on music at 8 kHz |
| Frames with ZCR > 244 (2× scaled): music | — | **0.0%** | **scaling ×2 would break the gate completely** |
| Max observed ZCR/frame (16k/8k) | 196 / 201 | — | both < 255 counter range |

**Measured; consistent with the 10B.1 note that ZCR is sample-count based**
(`docs/phase-10b.1-sampling-consistency.md`: "the number of zero crossings per frame is
unchanged for the same signal"). The data confirms and quantifies it: per-frame ZCR is
dominated by 300 Hz–4 kHz speech/music content, which survives 8 kHz sampling, so the
distribution barely moves (music p50 127→125). This is the OPPOSITE of a naive ∝-sample-rate
rescaling (×2 → 244), which the experiment shows would be WRONG (0.0% music frames above 244).
Consequences:

- `zcr_max=122` largely TRANSFERS to 8 kHz (music above-gate fraction drops from 71.7% to
  61.2% — the gate becomes a bit more permissive, not broken).
- Halving to 61 would over-suppress; scaling to 244 is catastrophic (0% music gated).
- The 8 kHz frame contains the same 256 *samples* = 32 ms, so onset/offset real-time delays
  double; the ZCR feature itself is count-based and nearly rate-robust — a genuinely useful
  finding for the decision.

## 3. Where 8 kHz still changes semantics (facts)

1. **Temporal resolution**: frame 32 ms, confirmation latencies 96/160 ms (vs 48/80 ms).
   Endpoint product feel: onset event ~1 frame-late relative to 16 kHz — acceptable for
   push-to-talk-style capture, measurably worse for short interjection capture.
2. **EMA time constants**: zema/eema tau doubles (≈2.05 s) unless EMA_SHIFT drops to 5. The
   488 ns RTL closes timing at both rates (characterization), so parameter re-tuning at 8 kHz
   is a Phase 10C evaluation task, not an RTL rewrite.
3. **Spectral ceiling**: energy of 4–8 kHz content is removed (measured 2× energy drop p50),
   slightly narrowing the energy dynamic range; thresholds on the absolute scale
   (1e6/2.5e5 vs p50 1.75e8) still have >100× margin.
4. **ZCR counter range**: 8 kHz white-ish noise can approach ~fs/4≈2000 sign changes/s → ≤255
   per 256-sample frame; observed max 201 — the 8-bit counter remains adequate at 8 kHz
   (same headroom conclusion as 16 kHz, measured max 196).

## 4. Power/area impact (hypothesis, explicitly)

RTL datapath is sample-count based (256 samples/frame) → cell/area identical at both rates.
Real dynamic power at 8 kHz vs 16 kHz, if clocked at the minimum:

- baseline/advanced critical path (Phase 10B PPA) closes at ≤100 ns (WNS 0) → 8 kHz PCM
  needs only 1 sample/125 µs, 16 kHz needs 1 sample/62.5 µs: the VAD can run at ANY clock
  between ≈16 kHz (bare sample throughput) and its 100 ns (10 MHz) closure limit.
- At the same clock frequency, algorithmic power is IDENTICAL per frame between rates (same
  operations per frame); the difference is wall-clock time per frame (32 vs 16 ms) — so
  energy-per-audio-second is 2× lower at 8 kHz only if the clock is slowed to match the
  slower sample arrival (e.g. clock-gating / deep-sleep between samples), which the current
  RTL does not implement. Without gating, energy/audio-second ≈ same.
- Label: HYPOTHESIS pending a clock-gated power measurement with representative activity
  (Part D of 10B.1 already showed reported power is default-activity tool estimate).

## 5. Benchmark configuration readiness (8k vs 16k scaffolding, no tuning)

`analysis/benchmark/eval_config.py` now carries a per-rate spec (frame, confirmation frames,
EMA shift, zcr_max marked `rate_derived=True/False`) — 16 kHz values are the current frozen
set; the 8 kHz block keeps `zcr_max=122` and `EMA_SHIFT=5` as **starting candidates only**,
flagged `requires_revalidation: true`. No 8 kHz corpus exists (source datasets are 16 kHz;
an 8 kHz benchmark would run the decimated signal — the exact pipeline measured in §2).
Running an 8 kHz benchmark is supported by `prepare_corpus --rate 8000` path in the script
but deliberately NOT executed against the 16 kHz-tuned thresholds to avoid mixing
non-revalidated results into the 16 kHz baseline tables.

**Gap list (for the decision)**:
- No native 8 kHz corpus (8k results would be derived by decimation; acceptable for feature
  statistics, less so for final acceptance).
- 8 kHz thresholds not revalidated on held-out data (would need dev-split re-tune + test).
- Product endpoint-latency requirements (max acceptable onset/offset latency) not specified
  by the user yet.

## 6. Recommendation (evidence-backed; decision reserved to user)

1. **The strongest measured finding**: the advanced candidate's key features are rate-robust —
   per-frame ZCR barely moves between 16 kHz and 8 kHz on this corpus (music p50 127→125),
   confirming the 10B.1 sample-count argument quantitatively. So a switch to 8 kHz is NOT
   blocked by feature incompatibility; it needs a modest revalidation of `zcr_max` margin
   (music-above-gate fraction drops 71.7%→61.2%, i.e. the gate gets more permissive, it does
   not break).
2. What 8 kHz genuinely costs: temporal resolution (frame/latency ×2), 4–8 kHz spectral
   detail, and product-relevant detection of fast/short speech; what it saves: PCM bandwidth
   ×2, host buffers ×0.5, and (with clock gating, unimplemented) potential idle energy ×0.5.
3. WebRTC reference is valid at both rates (8 kHz supported), so comparison integrity is kept
   either way.
4. **Suggested default** (pending user): keep **16 kHz** as the Phase-10C evaluation/detection
   rate (better endpoint latency + spectral coverage; the RTL timing headroom easily supports
   16 kHz input cadence) and treat 8 kHz as the low-power/low-bandwidth fallback profile.
   If the product mandate is strict 8 kHz (as the original goal line states), the audit shows
   it is feasible with revalidation, not with parameter doubling.

Final choice = user decision (§5 gaps + product latency spec). No RTL/param change was made
in this phase.

## Reproduce

```bash
export LD_LIBRARY_PATH=~/workspace/_openvad_mig/python312/lib
cd ~/workspace/open-vad-rtl
tools/venv/bin/python analysis/benchmark/samp_experiment.py   # -> analysis/benchmark/samp-experiment.json
```
