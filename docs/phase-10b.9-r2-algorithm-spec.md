# Phase 10B.9 — R2 Algorithm Specification (M3H16RC8, normative)

Status: SPEC FROZEN for RTL implementation. Every rule below corresponds 1:1 to the bit-exact
reference `model/r2_bitexact.py` (SHA in `model/r2_spec_manifest.json`), whose equivalence to the
Phase 10B.8 research candidate `analysis/benchmark/cand10b8_models.py` (SHA a33092c0…) is verified
on ALL 919 prepared-v3-dev recordings and 12 synthetic streams (0 frame mismatches; tests
`tests/test_r2_bitexact.py`, 70 checks green). Parameters are READ from the 10B.8 registry
(`results-10b.8-mechanism-research/confirmation-shortlist.json` / `candidate-sha256.json`,
cfg SHA `fa9d66104d67c3f605bd30e9fdd767fd3fff325ad069bcb8c5e45b373074673d`) — never re-typed.

## 1. Input contract

- PCM: signed 16-bit (−32768..32767), 16 kHz, mono, one sample per clock with `sample_valid`
  (same handshake as frozen baseline `rtl/pcm_vad.sv`; out-of-range values impossible by width).
- Frame: FRAME_LEN=256 consecutive valid samples (16 ms), non-overlapping; invalid samples
  neither accumulate nor advance the frame index (baseline semantics preserved).

## 2. Frame energy (identical datapath to frozen baseline)

`E = (Σ_{i=1..256} x_i²) >> 8`, unsigned, truncating; x² ≤ 2^30, acc ≤ 2^38 (39-bit), E ∈ [0, 2^30].
Max frame = 2^30 exactly (all-−32768). No rounding term.

## 3. Adaptive floor — window min-tracker (mode F1)

State: FIFO ring `win` of at most W=128 energy values (31 bits each); floor F (31 bits).

Initialization (reset): `win = ∅`, `F = onset_t_abs = 1_000_000`.

Per-frame update, ORDER NORMATIVE (occurs BEFORE the frame's threshold comparisons; the frame's
own energy participates in its decision — same-frame causality, see §7):
1. append E to `win`;
2. if `len(win) > 128`: remove OLDEST (evict-after-append);
3. if `len(win) > 8` (i.e. ≥9): `F ← 9th smallest of multiset win` = `sorted(win)[8]`,
   **duplicates counted** (multiset k-th, NOT k-th distinct);
   else F keeps its current value (warm-up frames 0..7 keep F=1_000_000).

No clamp is applied to F itself in this mode (bounded by construction: F ≤ 2^30; warm-up
minimum is the init value). The clamps act on the THRESHOLDS (§4).

Measured dynamic properties (tests 3a–3e2; also normative acceptance numbers):
- downward step response: exactly **9 frames** (k+1) of a lower level move F down;
- upward step response: exactly **120 frames** (W−k) of a higher level move F up;
- warm-up: frames 0..7 F=1e6; first kth evaluation at frame index 8.
This asymmetry (fast fall / slow rise) is a design property of the k-th order statistic with
k=8, W=128: it protects sustained speech from being absorbed (rise needs ~1.9 s) while tracking
background drops quickly (~144 ms).

## 4. Thresholds (pure shifts — the selected constants are powers of two)

With k_on = 4.0 (cfg k_on_q8=1024) and k_sus = 2.0 (cfg k_sus_q8=512):
- `thr_on_raw  = F << 2`          (33 bits, ≤ 2^32)
- `thr_on      = max(thr_on_raw, onset_t_abs=1_000_000)`
- `thr_quiet_raw = F << 1`        (32 bits)
- `thr_quiet   = min(max(thr_quiet_raw, sus_t_abs=250_000), sus_t_max=16_000_000)`
No rounding, exact arithmetic. Recomputed every frame from the JUST-UPDATED F (§3 order).
Invariants (test 13/14c): `250_000 ≤ thr_quiet ≤ 16_000_000`, `thr_on ≥ 1_000_000`.

## 5. Onset / sustain / release evidence (no rise gate; no modulation)

- onset evidence (frames entering from LISTENING/RELEASED): `E ≥ thr_on`; must hold for
  ONSET_FRAMES=3 CONSECUTIVE frames (any failure resets the counter). R2 has rho=0 —
  the 10B.8 rise gate is NOT part of this spec (that is R1's differentiator, §9).
- quiet evidence (exit path): `E < thr_quiet`.
- keep evidence: `E ≥ thr_quiet` while ACTIVE/HANG/RELEASING.

## 6. FSM — states, order, priorities

States (3-bit encoding): 0 LISTENING, 1 ACTIVE, 2 HANG, 3 RELEASED, 4 RELEASING.
`speech_active = (state ∈ {ACTIVE, HANG})` — registered output, aligned with the frame's
`frame_valid` pulse like the baseline convention. Derived edge pulses:
`speech_start` = rising edge of active; `speech_end` = falling edge of active. (RC8 cancel
therefore emits an extra start pulse; release emits end at RELEASING ENTRY — see state-machine
doc for the full pulse contract.)

Per-frame evaluation ORDER (normative):
1. floor update (F), then thresholds (§3–4);
2. refractory countdown decrement (R=0 for R2 → no-op, kept structural);
3. single transition from current state per the priority table in state-machine doc §2.

Transition summary (full table + latencies: docs/phase-10b.9-state-machine.md):
- LISTENING/RELEASED → ACTIVE after 3 consecutive onset frames (onset counter c_on 2 bits).
- ACTIVE → HANG on FIRST quiet frame (hang counter loaded 16). HANG is still active.
- HANG → ACTIVE ("hang-recover") on any non-quiet frame; HANG → RELEASING when the 16 HANG
  frames are exhausted with quiet evidence (hang_cnt reaches 0 at HANG-entry+15, transition on
  the 17th quiet frame).
- RELEASING (active=0, release counter c_rel loaded 8) → RELEASED after 8 more consecutive
  quiet frames; any non-quiet frame → **release-cancel** → ACTIVE directly WITHOUT onset
  confirmation (this is the anti-chatter path; it re-asserts speech_start).
- RELEASED ≡ LISTENING behaviour for R2 (refractory 0); the state is retained for structural
  parity with the R-parameter and may be merged in RTL ONLY if the parameter is tied to 0
  (noted as optional optimization, semantics unchanged).

Measured timing constants (tests 9a–9g): pure-quiet run from ACTIVE: HANG occupies frames
q#1..q#16, RELEASING q#17..q#24, RELEASED observed at q#25; active falls at q#17 (16 frames =
256 ms hangover); full release = 25 quiet frames = 400 ms. Boundary cases are pinned by the floor
response tests (3d2/3e2) and hangover tests (9g). Blip tolerance: single quiet frames never leave
ACTIVE; isolated loud frames from idle never start speech (needs 3 consecutive ≥ thr_on).

## 7. Same-frame causality (RTL timing constraint)

The thresholds used to decide frame t are computed from the window that ALREADY CONTAINS E(t).
Consequences, all verified in tests (5a, warm-up 2a/2b): during the first 8 frames the init floor
applies; a loud onset at frame 0 confirms at frame 2 (index 2) because thr_on=4e6 during warm-up.
RTL pipeline MUST therefore compute kth(E_0..E_t) before the comparators of frame t
(compute-budget: 256 clk/frame, ample). Choosing thresholds from t−1 instead is a SEMANTIC CHANGE —
forbidden without re-running the equivalence suite and bumping this spec version.

## 8. Saturation / overflow rules

Every store is width-checked in the reference model (masks + explicit OverflowError):
- E, F: 31 bits (max 2^30 reachable, no overflow path);
- thr_on: 33 bits; thr_quiet intermediate: 32 bits, post-clamp value ≤ 16e6 (<2^24);
- counters: c_on ∈[0,2] (saturates by transition at 3), hang ∈[0,16], c_rel ∈[0,8] — all load/
  decrement guarded as in the reference; frame counter 32-bit wrap allowed (diagnostic only).
There is no signed arithmetic anywhere except the input sample square (x² non-negative by
construction, 32-bit product truncated to 31 information bits, exactly the baseline rule).

## 9. Scope and limits (normative honesty, from 10B.8 confirmation, full-dev)

Claims this spec is entitled to make: clean event FA/h 887.2→**0.0**, clean fragmentation
0.308→**0.0032**, clean coverage 0.842→**0.964**, music stuck 67→**33**/100, noise stuck
60→**49**/99, mixed coverage preserved (min 0.84 vs B0 0.80), best paired stability
(frac_much_worse 0.097). NOT entitled: (a) F2 background false-START remains — pre_active up to
0.98 mixed; (b) music FA/h 243.5 is 3% ABOVE B0 235.9 (PG1 fail; noise FA 422.7 < 522.7 better);
(c) research gates: passes only PG6+PG8 of PG1–8 — DEV-CANDIDATE, never "validated" (heldout-v2
sealed, untouched); (d) music GT is category-level (sung content unlabelled); mixed-lead
construction lacks a physical onset jump (see 10B.8 onset-evidence doc). R1 (rise gate) is a
DIFFERENT candidate and is NOT merged into this spec.
