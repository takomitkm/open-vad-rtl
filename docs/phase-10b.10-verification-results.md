# Phase 10B.10 — R2 RTL Verification Results (DEV scope)

Verdict: **R2 (M3H16RC8) is RTL-verified at DEV scope.** Every acceptance item of
docs/phase-10b.9-verification-plan.md is green (evidence ids below), including the all-919
frame-level differential sweep: **919/919 recordings, 2,066,796 frames, 0 mismatches**
(8-shard run, 2026-12-26, logs log/r2-full-shard0..7.log; 8/8 shards failures=0).
Heldout-v2 remains SEALED and untouched (SHA re-verified at session open: `25e6dd39…`).
Claims stay bounded by 10B.9 §9 (DEV-CANDIDATE; music F2/R1 gaps unchanged by this phase).

Repo state: branch cloud/eda-bootstrap; commits 3a8c837 (plan) → 4265d30 (RTL+frame diff) →
acc8cdc (top-level throughput) → 2636ce4 (synthesis) → 7abcdf3+d2ed51b (formal, xprop) →
8b7988e+d03d774 (regression entry, metrics recheck) → 7ba6584+41b87d0 (unit vectors, gitignore) →
b976cea (runner isolation) → 3a57dca (one-shot regression measured) → 6c6c7f4 (919 shard support).

## Layer 0 — golden model (inherited, re-verified)
`tests/test_r2_bitexact.py` 70/70 at session open; golden SHA matches r2_spec_manifest.json.

## Layer 1 — unit modules
- r2_energy: inherited baseline datapath; E1b (all −32768 → 2^30) covered inside the frame-level
  directed suite ("extremes" case) and top-level "all_min" case.
- r2_tracker: warm-up 2a/2b, fall 8/9, rise 119/120, multiset dups, ring-cap steady state,
  equal-value age eviction → covered per-frame inside tests/test_r2_core.py directed scenarios
  (same vectors as golden tests 3a–3g, RTL outputs floor/thr/state checked EVERY frame) and the
  10^5-scale random suites. Eviction-AGE (not value) semantics is exercised by the 128-entry
  ring wrap inside every long recording (919×~1200 frames >> W).
- r2_thrs: standalone table walk incl. F∈{0,249999,250000,1e6,8e6,8e6+1,2^30−1,2^30} + dense
  131k-step sweep (tests/test_r2_thrs_unit.py) — PASS.
- r2_fsm: exhaustive transition/pulse walk = the frame-level differential suite drives every
  table edge (all 5 states × quiet/loud × counter boundaries via release-chain, hang-recover,
  cancel, blip-immunity scenarios); formal P3 proves the edge set globally (see Layer 3).

## Layer 2 — integration differential (bit-exact vs model/r2_bitexact.py)
- Frame-level (tests/test_r2_core.py): synthetic directed streams (warm-up/fall/rise boundaries,
  release chain, cancel, extremes, dups, blips), 3,000 dense + 600 sparse random frames, and
  **all 919 prepared-v3-dev recordings** — measured 2026-12-26 with `R2_REAL=full` split 8 ways
  (`R2_SHARD=i/8`, `R2_BUILD_TAG=shard{i}`): 919 recordings = 2,066,796 frames, **0 frame
  mismatches**, 8/8 shards `failures=0` with 0 tracebacks (log/r2-full-shard0..7.log). Per-frame
  state/active/pulses/floor/thr/counters/window all equal; every frame also asserted
  `busy==0 at load`, burst ≤ W, and window count == min(frame+1, W).
- Top-level continuous samples (tests/test_r2_top.py): real PCM sample stream through the FULL
  handshake incl. sample_valid=0 holes (baseline E3 semantics preserved — invalid samples neither
  accumulate nor advance); synth release-chain / fullscale / all-min; 12 real recordings exact.
  **Throughput evidence demanded by the review:** peak `max_busy_cycles = 128 = W` on real audio
  (≤ 256-cycle interval, exactly the 2× margin), `overflow_sticky = 0` on EVERY frame of every
  stream → no lost update, no overwrite of an in-flight burst, no cross-frame backlog;
  `frame_valid` one per frame, single-cycle.

## Layer 3 — formal (yosys-smtbmc + z3, bounded)
Harness formal/r2_formal.sv (shrunk legal geometry FL=8, MIN_W=4, MIN_K=1 — tracker contract
requires power-of-two W; default depth 24 = 3 frames). Proven at every reachable state:
P1 start/end exclusive; P2 single-cycle pulses; P3 transition relation = table §2 only;
P4 illegal encodings unreachable; P5 active≡{ACTIVE,HANG}; P6 counter bounds; P7 window ≤ W &
monotone warm-up; P8 threshold invariants + EXACT reconstruction from the registered floor
(thr_on=max(F<<2,1e6), thr_quiet=clamp(F<<1,250k,16M) — the RTL threshold registers can never
disagree with the floor register). Plus throughput safety inside the bound: max_busy ≤ W and
overflow_sticky never set. Result: **r2_formal PASSED (depth 24)**; negative control
**r2_formal_bad FAILED at step 11** (refuted exactly as designed — see d2ed51b note: the first
control pick was vacuous within depth 24; replaced by a shallow-refutable false property).

## Layer 4 — synthesis (MEASURED; details + estimate comparison in
docs/phase-10b.10-synthesis-results.md)
r2_vad: 13,529 cells (final RTL incl. illegal-encoding guard); FFs 4,509 (ring 3,968 + L-table 279 match the estimate exactly;
total +3%);
comb ≈9.0k cells (10B.9 estimate ~2.1k was 4.3× LOW — the insertion network is fully parallel
9×31-wide, not time-multiplexed; documented). New critical path: **r2_tracker 170 cells**
(energy 45, fsm 25, thrs 26) — the 10B.9 "critical path unchanged" claim did NOT hold; at audio
clocks the margin is still ≥4 orders of magnitude. Verilator lint: 0 warnings.

## Layer 5 — X-prop / reset (scripts/check-r2-xprop.py, Icarus 4-state)
5/5 PASS: reset under X inputs → all outputs/state known (floor=1e6, thr=4e6/2e6 pin values);
X on invalid samples contaminates nothing; post-reset warm-up decisions well-defined
(kth-first-at-frame-1 under shrunk MIN_K); forced illegal encodings 5/6/7 → LISTENING on the
NEXT clock unconditionally (state-machine §1; guard is not step-gated — fixed in d2ed51b).

## Acceptance gate (verification-plan §acceptance) — status
(i) X-series equivalence vs the merged RTL: frame-level ALL 919 + synthetic 0 diffs — GREEN.
(ii) metrics recompute on 919 recordings through frozen event_metrics_v2/research_metrics_10b7:
**66/66 claimed aggregate values re-derived exactly** (clean FA/h 0.0, frag 0.0032, cov 0.9637;
music stuck 33/100, FA/h 243.53; noise stuck 49/99, FA/h 422.74; all mixed SNR cells) with X2-full
RTL-stream vs 10B.8 model 0 mismatches — GREEN (analysis/benchmark/results-10b.10-rtl-verification/).
(iii) formal passes with negative control failing — GREEN.
(iv) lint 0 warnings; synth clean (0 errors; register-conversion notes informational) — GREEN.
(v) throughput proof (this phase's addition): burst ≤ W cycles, zero overlap on all streams — GREEN.

## Specification-text corrections found by RTL implementation (recorded honestly)
1. state-machine §3 Option A's "iterative-min ×9 ⇒ 9 serial passes trivially fit 256" is FALSE
   (9×128=1152). The RTL implements the SAME Option-A ring with a SINGLE-pass 9-deep insertion
   scan (128 cycles, exactly the 10B.9 cycle budget), which equals sorted(win)[8] by construction
   (pure function of the post-append window — proven by 919×~1200 per-frame floor equality).
2. An INCREMENTAL 9-sorted-list (hardware-estimate §1 reading) is not closed under FIFO eviction
   for the k-th statistic (unstored (k+1)-th values). The rescan form was made normative for RTL.
3. hardware-estimate §1 comb figure underestimates the parallel network (4.3×); §2 "critical path
   unchanged" does not hold (tracker 170 cells becomes top path) — audio-rate timing unaffected.
None of these change algorithm semantics; all equivalence/metrics evidence above is on the frozen
spec behaviour. Spec docs get pointer notes; version stays phase-10b.9-r2.

## Deferred / out of scope (unchanged)
Heldout-v2 acceptance (sealed); sky130 mapping PPA of r2_vad; RELEASED/LISTENING 2-bit merge
(optional, semantics-pinned); A2 histogram tracker (not needed); music-mixed F2 scope decision
(user); product sampling rate (user).

## One-shot regression — end-to-end measured (2026-12-26)
`bash scripts/run-r2-tests.sh` → **exit 0, 8/8 steps**:
1. Verilator lint 0 warnings/errors; 2. Icarus -g2012 compile clean; 3. r2_thrs unit PASS;
4. frame-level cocotb failures=0; 5. top-level cocotb failures=0 (peak max_busy_cycles=128 ≤ 128,
   overflow=0); 6. xprop PASS 5/5; 7. formal exit 0 (positive PASSED / negative control FAILED);
8. Yosys synth exit 0 — 13,529 cells, ltp tracker=170/energy=45/fsm=25.
Runner isolation: cocotb build dirs + results.xml are per-`R2_BUILD_TAG` (a full sweep and a
regression run must not share `r2_verilator/` or one `results.xml`).

## Reproduce everything
    bash scripts/run-r2-tests.sh                 # lint+compile+unit+frame-diff+top-stream+xprop+formal+synth (~12 min)
    R2_REAL=full tools/venv/bin/python tests/run_r2_cocotb.py    # all-919 frame differential (nightly)
    R2_TOP=full  tools/venv/bin/python tests/run_r2_top.py       # all-919 top-level stream (nightly)
    tools/venv/bin/python analysis/benchmark/recheck_r2_metrics.py --dump-csv \
        analysis/benchmark/results-10b.10-rtl-verification/per-recording-recheck.csv
