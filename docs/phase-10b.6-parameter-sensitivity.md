# Phase 10B.6 — Parameter Sensitivity Analysis (frozen baseline design, v3-dev)

Evidence files: `results-10b.6-parameter-envelope/{sensitivity.json, sensitivity-ladder.csv,
stability.json, search-summary.json, aggregate.csv, per-recording.csv, search-space.json}`.
Scripts: `param10b6_sensitivity.py`, `param10b6_stability.py`, `param10b6_envelope.py`
(fast FSM proven equal to frozen `PcmVadModel._decide`: 4 param sets × 12 recordings, 0 mismatches).
Nothing frozen was modified; heldout never opened.

## 1. Frame-level energy separation (§2.1 layer 1) — threshold ladder (true audio)

Class percentiles (energy units): speech(GT-active) p05 513 / p50 1.1M / p95 18.0M;
noise p05 5.9k / p50 4.1M / p95 98.8M; music p05 359k / p50 24.2M / p95 155.9M.
Clean non-GT frames: p50 1,527.

| T (energy) | speech missed (E<T) | noise ≥T | music ≥T | clean-gap ≥T (false trigger) |
|---:|---:|---:|---:|---:|
| 10,000 | 3.6% | 94.2% | 98.3% | 20.5% |
| 65,536 | 10.0% | 89.2% | 97.3% | 3.2% |
| 100,000 | 12.3% | 87.3% | 97.0% | 1.5% |
| 250,000 | 19.9% | 81.0% | 95.7% | 0.04% |
| 1,000,000 (frozen ONSET) | **36.3%** | 68.1% | 91.6% | ~0% |
| 10,000,000 | 83.3% | 35.8% | 68.6% | 0% |
| 100,000,000 | 99.9% | 4.9% | 12.4% | 0% |

Frame-level facts:
- **ONSET_T trade-off is a hard monotone dial** with no sweet spot: ≤65k misses ≤10% speech but
  false-triggers on 3.2–20.5% of clean inter-segment gaps (→ lead/intra-clean FP events);
  ≥250k suppresses clean gaps to 0.04% but the 19.9–36.3% missed-speech fraction grows.
- **Offset/latch is worse**: the ONLY thresholds where noise/music become "quiet" (T ≥ 1e8) miss
  ≥99.9% of speech. Within any usable speech band (T ≤ 1e6), 81–96% of background frames stay
  above it → `E < OFFSET_T` for 5 consecutive frames is the rarest event in the data.
- SNR stratification confirms: mixed-lead frames ≥ONSET even at 250k: 71.4% (noise20) … 98.0%
  (music0); at 0 dB noise the lead is louder than 40% of speech frames. No threshold separates
  lead-noise from speech-start by level (mixed histograms fully overlap speech: noise5/0 p50
  7.5–8.0M vs speech p50 1.1M — background RAISES the frame energy).

## 2. Temporal continuity layer (§2.1 layer 2) — where the mechanism actually breaks

Release-opportunity census (frames below offset-threshold in 100 music / 99 noise recordings):

| offset T | music recs with ≥5-frame dip | music ≥40-frame dip | noise ≥5 | noise ≥40 |
|---:|---:|---:|---:|---:|
| 30,000 | 93/100 | 79 | 53/99 | 28 |
| 250,000 (frozen OFFSET) | 96/100 | 83 | 65/99 | 41 |
| 1,000,000 | 98/100 | 88 | 78/99 | 49 |

FACT — the dips exist, but they are ISOLATED islands: music below-fraction at 250k is 4.55%
of frames (median longest dip 198 frames, p90 411); a ≥5-frame dip occurs in 96/100 files, yet
B0 shows 15.1 predicted runs/recording on music — the FSM DOES release ~15 times and IMMEDIATELY
re-enters (91.6% of music frames ≥ ONSET_T, so 3 consecutive loud frames re-arm SPEECH), leaving
longest-false-activation median 130 s / worst 962 s. Clean GT inter-segment gaps: p50 17 frames,
377 of 378 gaps ≥3 frames — real speech pauses are LONG and FREQUENT (≈every 17
frames), loud-background dips are RARE (4.55% of time). **Speech is intermittent, loud background
is quasi-continuous: the temporal structure DOES differ — but the FSM's single
"dip ≥ OFFSET_FRAMES while E<OFFSET_T" rule cannot exploit it without re-triggering instantly.**

## 3. Event-level effects (§2.1 layer 3, from the 133-config envelope)

- **G1 (mixed event recall ≥0.90 @ every SNR): 0/133 configs pass.** Absolute ceiling observed:
  0.699–0.758 (noise/mixed, configs with OFFSET_T=ONSET_T=1e6, counters (1–5,1–3)) — and those
  configs explode pooled FA/h to 1,668–2,152 (G2/G3 fail by 3–4×). Within G2/G3-compliant configs
  (music FA ≤235.87, noise FA ≤653.4), the best mixed recall is 0.615 = B0 itself.
- **Gate-gaming exposed:** configs like `S2_300000_1000_1_40` pass G2+G3+G4+G5 (music FA 15.8/h,
  clean onset p95 65.6 ms) ONLY by never releasing (music-only stuck-on 100/100, 1.01 pred runs
  per recording, coverage≈1.0 with 1 counted TP per recording → G1 fails anyway at 0.46).
  Event-count gates reward the latch; stuck-on/longest-FA are the honest detectors of it.
  (Recorded as gate-set limitation; gates NOT changed.)
- **B0 is on a knife edge (stability, §4):** one-step neighbours of `S1_1000000_250000` move clean
  event recall by Δ up to 0.343 (250k→1000 offset) and music FA/h by 202; mean neighbour Δ = 0.106.
  The "low-firing" plateau (offset ≤1k) is stable (Δ 0.028) precisely because it is a single
  never-release state per recording — not a usable operating point.

## 4. Parameter interactions (§2.2–2.4)

- ONSET_T × OFFSET_T: strong. offset must stay ≤ onset (legal); the useful region collapses to
  either "fires a lot, releases a lot" (onset ≈ offset ≈ 1e6 → FA explosion) or "fires, never
  releases" (offset ≪ typical background → latch). No region does both.
- OFFSET_T × release counter: on music, counter 1→40 changes stuck-on 67→100/100 (latch worse);
  on clean gaps ≥17 frames mean, counters ≤3 frames never break speech continuity.
- ONSET_T × onset counter: with ONSET 65k–250k, onset_frames 1→5 adds ≤80 ms tail to onset but
  does not fix lead false starts (lead frames are 71–98% above even 250k — bursts are sustained,
  confirmation counters filter impulses, not loud background).
- Hysteresis × SNR: at 0 dB noise, speech-window energy p50 ≈ background p50 → hysteresis margin
  meaningless; at 20 dB noise it helps only until the next sustained loud noise stretch.
- Energy threshold × class: music is separable ONLY by extreme thresholds (≥1e8) that kill speech;
  noise is never separable by level from speech starts.

## 5. Direct answers to §2.1 questions

- clean speech frames below ONSET_T: 36.3% (frozen), 19.9% @250k, 12.3% @100k, 10.0% @65.5k.
- noise/music above ONSET_T: 68.1%/91.6% (frozen); above OFFSET_T: 81.0%/95.7%.
- SNR dependence: table §1 + sensitivity.json snr_layers (lead ≥1M: noise20 60.8% … music0 93.8%).
- **Does a threshold interval preserve weak onsets AND suppress background false starts? NO** —
  frame-level (§1), temporal (§2) and event-level (§3) analyses agree: the two requirements need
  opposite threshold positions, and the counters cannot bridge them because background above-time
  is quasi-continuous while release requires sustained quiet.
