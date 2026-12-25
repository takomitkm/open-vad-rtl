# Phase 10B.5 — Frozen Baseline Mechanism Diagnosis (observations + hypotheses separated)

All numbers from `results-10b.5-diagnostics/` (v3-dev, frozen baseline, nothing modified).
True frame energies: `E = (Σx²)>>8`, ONSET_T = 1,000,000, OFFSET_T = 250,000, confirmation 3/5.

## 1. Energy distributions vs the frozen thresholds (FACT)

| frame category | frames | E ≥ ONSET_T | E ≥ OFFSET_T | E p10 | E p50 |
|---|---:|---:|---:|---:|---:|
| clean speech (GT-active) | 29,657 | **0.637** | 0.801 | 65,945 | 2,288,529 |
| clean non-speech (inter-segment) | 7,116 | 0.000 | 0.000 | 152 | 1,527 |
| noise-only (all) | 137,319 | **0.681** | 0.810 | 51,913 | 4,134,871 |
| music-only (all) | 1,438,520 | **0.916** | 0.957 | 1,380,763 | 24,178,294 |
| mixed lead/tail (2 s regions) | 160,000 | **0.761** | 0.845 | 48,825 | 13,000,907 |

Reading: on CORRECTED audio the absolute thresholds are badly placed —
only 63.7% of speech frames reach ONSET_T (hence frame recall 0.84 and the onset tail: weak
beginnings sit 1–2 orders below the threshold), while **91.6% of music and 68.1% of noise frames
are already above ONSET_T and 95.7%/81.0% above OFFSET_T** — loud background material never lets
the FSM leave SPEECH once entered (the offset path requires E < 250k).
The parameters were selected in Phases 5/6 **on the corrupted corpus (DATA-1)** where sample
levels were effectively `low-8-bits<<8` (uniform ~127-scale); on true audio every calibration
relation is different. That is the root mechanism behind the 10B.4R dev numbers.

## 2. Answers to the spec's five questions (FACT vs HYPOTHESIS separated)

1. **"Is ONSET_T too low for current real audio?"** For negatives yes, for speech partly no:
   FACT — music/noise/lead frames exceed it 92%/68%/76% of the time (too LOW as a speech
   discriminator), while 36.3% of speech frames fall below it (too HIGH for weak speech).
   The single absolute threshold cannot separate the classes on level alone —
   HYPOTHESIS: no energy threshold alone can, given the p50 overlap (speech 2.3M vs noise 4.1M);
   a feature-based distinction (spectral/periodicity) or level normalisation would be needed.
   (Not claiming a specific new threshold works.)
2. **"Does OFFSET_T cause noise stuck-on?"** FACT — yes: 81.0% of noise and 95.7% of music
   frames are ≥ OFFSET_T, so `quiet_cnt` almost never reaches 5 consecutive quiet frames;
   music-only stuck-on 67/100 records, longest false activation median 130 s / worst 962 s.
3. **"Does the hysteresis/confirmation trap states?"** FACT — structurally yes on loud
   backgrounds: once in SPEECH, exit needs 5 consecutive frames below 250k, which sustained
   loud material never provides; the LISTENING↔SPEECH pair is a latch on such inputs.
   In clean inter-segment gaps (E ~1.5k) the release works (0% above thresholds).
4. **"Is mixed recall polluted by lead activation?"** FACT — quantified in the mixed analysis:
   84.8% of all mixed GT events are class A (already active at onset); music conditions 96–99%;
   and music recall is additionally capped by capacity-1 matching vs 3.9-segment GT (0 E-class,
   all 308 events physically covered, metric counts 88–92 tp).
5. **"Do fixed params suit all categories?"** FACT — no: same thresholds give frame FPR 0.089
   on clean but 0.96 on music-only; the design point matches neither modern true-level speech
   (misses 36% of its frames) nor loud non-speech rejection.

## 3. FSM / endpoint notes (FACT, from source)

- `_decide`: LISTENING counts consecutive E ≥ ONSET_T (3) → SPEECH (start pulse); SPEECH counts
  consecutive E < OFFSET_T (5) → LISTENING (end pulse). No timeouts, no energy tracking, no
  features other than mean-square energy. Widths bounded (ACC 39-bit, no overflow; 4.2 hardening).
- Endpoint pre/post-roll (Phase 9 host ring: 300 ms/200 ms) sits OUTSIDE the detector grid; it
  does not alter any reported frame/event metric (metric audit case 16: no padding inside metrics).

## 4. What this means for candidates (no tuning performed here)

Any candidate (incl. the planned Hybrid) must address BOTH:
(a) release path on loud steady non-speech (stuck-on), and
(b) onset path for weak speech (energy below 1e6 on 36% of true speech frames).
Fixing (a) alone cannot lift mixed event recall above the capacity-1 ceiling unless releases
between GT segments actually happen (mixed analysis §2.2a); fixing (b) alone floods FA.
These are constraints for the next phase's design, not results.
