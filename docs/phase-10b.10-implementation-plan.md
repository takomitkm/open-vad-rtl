# Phase 10B.10 — R2 RTL Implementation & Bit-Exact Verification (plan)

Status: COMPLETE (2026-12-26) — R2 RTL-verified at DEV scope; all layers green, all-919 frame sweep
0 mismatches (2,066,796 frames). See docs/phase-10b.10-verification-results.md and
docs/phase-10b.10-synthesis-results.md. heldout-v2 stays SEALED.
Golden model, spec, and Layer-0 acceptance are DONE (Phase 10B.9, `model/r2_bitexact.py`
SHA `398e7be0…`, `tests/test_r2_bitexact.py` 70 green, `model/r2_spec_manifest.json`).
This phase produces the RTL and proves it bit-exact + throughput + timing, per
docs/phase-10b.9-verification-plan.md, with **every step pushed to origin/cloud/eda-bootstrap**.

## 0. The one risk the user flagged (min-tracker throughput/timing) — resolved by construction

The review requires the min-tracker's cycle budget to be **empirically proven in RTL**, not
assumed from the spec's "128/256, 2× margin" line. Two facts established before coding:

1. **The 10B.9 estimate text is self-inconsistent and must not be trusted as a pass.**
   - state-machine §3 (Option A) literally lists `iterative-min ×9` / "9 serial passes" and
     claims "256 clk/frame budget ⇒ 9 serial passes also trivially fit". That is FALSE:
     9 passes × 128 ring items = **1152 cycles/frame > 256**. It would NOT fit.
   - hardware-estimate §1 says "9-sorted-list serial insert, 128 cycles" but the *incremental*
     9-sorted-list with FIFO eviction it describes is **not closed under k-th order statistic**:
     when the evicted oldest value equals the current 9th-smallest and the incoming value is
     larger than the (unstored) 10th-smallest, the 9th slot needs a historical value the
     incremental table never kept → wrong floor, and no eviction-order/warm-up invariant saves it.
     This is exactly the "floor used the wrong frame's window" failure the review names.

2. **Chosen microarchitecture (NORMATIVE for this phase): per-frame FULL RESCAN.**
   - Ring `win[0:127]` (7-bit write pointer, 8-bit count) is the single source of truth;
     `E(t)` is appended (append-then-evict-oldest) on the energy-complete cycle.
   - A burst then walks all `cnt` ring entries **once**, inserting each into a 9-deep sorted
     array `L[0:8]` initialised to a sentinel `> 2^30`. After the walk, `floor = L[8]`
     (valid only when `cnt > 8`, else holds reset value 1_000_000). Pure function
     `f(multiset) = k-th`, duplicates counted → matches `sorted(win)[8]` by construction.
   - Cost: exactly `cnt ≤ 128` cycles/frame at one item/cycle (one combinational 9-wide
     insertion network per cycle). 128 < 256 → **2× margin**, and the burst runs *parallel to*
     the still-accumulating next frame (ring is written once per frame, read-only during the
     burst), so the next energy write at cycle 256 always lands after the current burst ended.
   - Framing of the three review sub-questions, each backed by an assertion in Layer 2/throughput:
     (a) the update is NOT single-cycle — it is a multi-cycle burst, but (b) it completes within
     the frame interval (≤128 of 256 cycles), and (c) there is NO cross-frame pipelining or
     backlog: `tracker_busy` is deasserted before every `energy_complete`, checked by
     assertion `throughput_no_overlap` (never high when a new frame energy is published).

## 1. Same-frame causality (spec §7) and frame_valid alignment

Frame `t`'s decision uses `kth(E_0..E_t)`; the burst that yields `floor(t)` starts at
`t`'s energy-complete cycle and its result is consumed on the SAME `frame_valid` pulse that
publishes frame `t`. Consequence for the harness: `frame_valid` is raised on the burst-done
cycle (≤128 cycles after the 256th sample), and one `frame_valid` per frame, in order, never
merged/split — verified by cadence assertion `one_frame_valid_per_energy_complete`. The
golden model is frame-driven, so the cocotb differential drives "energy → wait for
frame_valid → compare"; the ≤128-cycle intra-frame latency does not affect per-frame equality.

## 2. Modules (rtl/r2_vad.sv)

| module | source of truth | notes |
|---|---|---|
| `r2_energy` | frozen `rtl/pcm_vad.sv` datapath | 39b acc, E=acc>>8 (31b), `energy_complete`+`energy_next` comb, `frame_valid`+`frame_energy` reg |
| `r2_thrs` | fixed-point spec §4 | comb: thr_on=max(F<<2,1e6) (33b), thr_quiet=clamp(F<<1,[250k,16M]) (24b) |
| `r2_tracker` | state-machine §3 Option A (rescan) | ring+9-insert burst, `busy`/`done`, `floor` |
| `r2_fsm` | state-machine §2 table | 5-state, c_on/hang/c_rel, refr tied 0, pulses; illegal enc→LISTENING |
| `r2_vad`  | integration | top handshake identical to baseline + debug ports floor/thr_on/thr_quiet/state |

Widths exactly from fixed-point spec §1; no runtime mul/div/rounding (both k are powers of two).
Parameter-validity + `default_nettype none` + Verilator `-Wall` clean, mirroring repo idiom.

## 3. Verification ladder → commits (each pushed)

- L1 unit cocotb: `r2_tracker` (warmup 2a/2b, dup ladder 3a/3c, fall 8/9 3d2, rise 119/120 3e2,
  ring cap 3g, equal-value age eviction), `r2_thrs` table walk incl clamp edges, `r2_fsm`
  exhaustive 5-state × {quiet,loud} × counter boundaries incl cancel pulse contract.
- L2 integration cocotb differential vs `model/r2_bitexact.py.R2Vad`: random valid/invalid
  masks, structured blocks, extremes, reset-mid-frame; bit-exact per frame incl floor/thr/state/
  pulses. Real audio: **all 919 prepared-v3-dev** recordings via frozen v3 loader, 0 frame diffs.
- Throughput probe: cycle counters instrument the burst; assert busy_cycles ≤ 128, busy not
  high at any energy_complete (no overlap), and 919-record stream produces exactly one decision
  per frame with correct window (floor equals model every frame → wrong-window would diff).
- L3 formal (yosys-smtbmc + z3, FRAME_LEN shrunk): P1 start/end exclusive, P2 single-cycle
  pulses, P3 legal-edge-only, P4 illegal enc unreachable, P5 active=={ACTIVE,HANG}, P6 counter
  bounds, P7 window count ≤ W & warmup, P8 thr invariants. Negative control `r2_formal_bad.sv`
  MUST fail (mirrors vad_formal_bad convention).
- L4 synthesis: `yosys synth -top r2_vad; stat; ltp -noff` → report **actual FF/gates/logic-depth
  side-by-side with the 10B.9 estimate** (estimates ≈4.37k FF / ≈2.1k gates are planning figures,
  NOT results; this phase owns the real numbers). Verilator lint 0 warnings.
- L5 xprop: extend check-xprop pattern — reset-all-X, first-frame well-defined floor path,
  illegal-state X-injection → LISTENING guard.

## 4. Acceptance gate (verification-plan §acceptance)

All layers green AND (i) X1/X2 re-run vs merged RTL = 0 diffs, (ii) 919 metrics recompute via
frozen event_metrics_v2 + research_metrics_10b7 match golden (0 event deltas; DEV scope only),
(iii) formal props pass with negative control failing, (iv) lint/synth 0 warnings, AND (v) the
throughput probe shows busy ≤128/frame with no overlap across the full 919 stream. Then docs +
roadmap may mark R2 "RTL-verified (dev scope)". Heldout-v2 acceptance is a SEPARATE future
user-authorised step; heldout stays sealed. Estimated vs synthesized FF/gate numbers reported
separately from 10B.9 onward.

## 5. Standing rules honored
Heldout never read; invalidated pre-10B.4R results never reused; gates never bent to results;
exploration labelled DEV-CANDIDATE; deletions → recycle; Python pre-checked (py_precheck+ruff)
before run; Icarus needs `-g2012`; every Python sourced with
`LD_LIBRARY_PATH=/home/takomi/workspace/_openvad_mig/python312/lib`.
