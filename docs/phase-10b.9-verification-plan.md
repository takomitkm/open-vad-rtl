# Phase 10B.9 — R2 Verification Plan (RTL phase; golden model already passes §5 vectors)

Scope: the ladder the future RTL must clear, reusing the repository's established verification
infrastructure (scripts/run-tests.sh, run-adv-tests.sh patterns; cocotb 2.0.1 + Verilator 5.032 +
Icarus 12.0 + Yosys 0.52 + Z3 4.13.3). The Python-side half of this plan is DONE and green
(`tests/test_r2_bitexact.py`, 70 checks, incl. X1/X2 equivalence to the 10B.8 research model on
100 sampled + (separately) all 919 v3-dev recordings, 0 frame mismatches).

## Layer 0 — golden model (COMPLETE)

Inputs: frame-energy streams (and a sample-level `EnergyAccum` with invalid/valid mix, out-of-range
rejection). Checks per vector: state, active, start/end, floor, thr_on, thr_quiet, counters.
Coverage vs spec §5 items 1–15:
reset/warmup/floor-init/floor-update+eviction (incl. 8/9 fall and 119/120 rise exact boundaries,
multiset duplicates), low-bg, burst, sustained, short-pause absorbed, long-pause release chain,
hang countdown (16/8 frames + no-early-release at 15), RELEASED→re-onset (3-frame), RELEASING
cancel (no-onset reopen + extra start pulse), counter bounds (c_on/hang/c_rel never out of range,
frame monotonicity, blip immunity), EMAX/E0, long-run (60k frames: legal states only, window
size pinned == W, ACTIVE never →LISTENING), widths invariants over 4k random frames, and the two
equivalence suites. All OK.

## Layer 1 — RTL unit modules (RTL phase)

1. `r2_energy` — instantiate the existing baseline energy datapath unchanged; existing cocotb
   coverage inherited; add E1b vector (all −32768 → exactly 2^30).
2. `r2_tracker` (A1) — cocotb directed: fill >8 frames warmup (2a/2b), duplicate ladder (3a–3c),
   fall 8/9 + rise 119/120 boundaries (3d2/3e2), ring overflow steady state (3g), eviction age
   order with equal values. Golden stream: 10⁵ pseudo-random energies (fixed seed 2026) +
   919-recording real energy streams → per-frame F,thr equality.
3. `r2_thrs` — combinational: table walk over F ∈ {0, 249999, 250000, 1e6, 8e6, 2^30−1, 2^30} →
   thr_on/thr_quiet exact (incl. clamp edges).
4. `r2_fsm` — vector-driven transition walk matching state-machine §2 table exhaustively
   (all 5 states × {quiet,loud} × counter boundary values; plus pulse contract incl. cancel).

## Layer 2 — integration

- Icarus directed tbs (pattern: tb/pcm_vad_tb.sv): full handshake incl. `sample_valid=0` gaps
  (test E3 behaviour), reset mid-frame, continuous stream; assert `frame_valid` cadence,
  pulse one-cyclicity, start/end == active edges (formal prop transfer).
- Cocotb differential vs `model/r2_bitexact.py.R2Vad` (pattern run_adv_cocotb): random valid/invalid
  masks, structured blocks, extremes; bit-exact per frame.
- Real-audio: subset harness on prepared-v3-dev `.npy` (pattern test_adv.py real-audio module;
  full 919 optional nightly) — outputs must equal golden AND equal the 10B.8 model's active
  stream (regression anchor for the spec's measured metrics claims: clean FA/h 0.0, frag 0.0032,
  cov 0.964, stuck 33/49 — recompute via frozen event_metrics_v2 + research_metrics_10b7 during
  RTL acceptance; these numbers are DEV-scope only, heldout stays sealed).

## Layer 3 — formal (yosys-smtbmc + z3, bounded)

Harness `formal/r2_formal.sv` (pattern: FRAME_LEN=4, ONSET/OFFSET_FRAMES=2/2 for depth 24):
properties (baseline set + new): (P1) start/end mutually exclusive; (P2) pulses single-cycle;
(P3) state changes only via legal edges of table §2 (encode transition relation); (P4) illegal
encodings unreachable; (P5) active == (state∈{ACTIVE,HANG}) at all times; (P6) hang/c_rel/c_on
within bounds at all times; (P7) window count ≤ W monotone warmup; (P8) thr_* invariants
(250k≤thr_quiet≤16M ∧ thr_on≥1M ∧ thr_on = max(F<<2,1M) consistent).
Negative control `r2_formal_bad.sv` (mutate: load 17 or skip RC; MUST fail) following the
vad_formal_bad convention.

## Layer 4 — synthesis + PPA sanity

Yosys `synth -top r2_vad; stat` (expect +~4.3k FFs as hardware-estimate §1; comb delta small;
no $mem for ring unless register-file chosen); Verilator lint -Wall clean; 0 warnings target;
then optionally the LibreLane/SKY130A mapping flow from Phase 10A (NOT part of this spec's
acceptance; PPA claims belong to a later phase; no new tapeout commitments).

## Layer 5 — X-prop / reset

scripts/check-xprop.py extension: reset-all-X simulation start, first-frame decisions well
defined (floor init path), 3 directed checks pattern + one exhaustive X-injection on state reg
(illegal encoding → LISTENING guard, state-machine §1).

## Acceptance gate for "RTL bit-exact"

All layers green AND: (i) X1/X2 equivalence re-run vs the MERGED RTL (0 diffs), (ii) metrics
recompute matches the golden model on 919 recordings (0 event deltas), (iii) formal props pass
with negative control failing, (iv) lint/synth 0 warnings. Only then may docs/roadmap mark R2
"RTL-verified (dev scope)"; acceptance on heldout-v2 remains a SEPARATE future user-authorized
step (sealed until then, protocol-10b.3-v1 lineage intact).

## Known deferred decisions (not blockers)

- RELEASED/LISTENING merge (2-bit state) iff R tied 0 — allowed, must keep debug state mapping.
- A2 tracker variant — equal semantics required; only if A1 FF pressure becomes binding.
- frame_index width/visibility — diagnostic only.
