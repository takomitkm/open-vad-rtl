# Phase 10B.9 — R2 Hardware Estimate (pre-RTL; derived, not measured silicon)

Basis: fixed-point widths (docs/phase-10b.9-fixed-point-spec.md), state machine (§state-machine),
and the reusable energy datapath of frozen `rtl/pcm_vad.sv` (2148 cells / 87 FFs @Yosys 0.52,
repo 10B.3/10B.4R logs). Estimates use standard sky130-class library factors
(FF≈8 gates equiv, 31-bit comparator ≈ 70–80 gates, 31-bit 2:1 mux ≈ 3×31 gates); they are
order-of-magnitude design figures for planning, explicitly NOT synthesis results.

## 1. Block budget

| block | FF | gates (comb) | cycles/frame (budget 256) | notes |
|---|---:|---:|---:|---|
| energy datapath (reused) | 39+8+31 ≈ 78 | ≈ baseline's (acc/square) | pipelined in sample clock | verbatim from pcm_vad |
| **min-tracker A1 (NORMATIVE): 128×31 ring + 9-sorted-list serial insert** | 3,968 + 279 + 14 = **4,261** | ~1.6k (one 9-cmp/10-mux stage, time-multiplexed) | **128** (2.0× margin) | exact multiset kth; early-exit when E > current 9th (most loud frames: 9 compares) |
| min-tracker A2 (alternative): ring + 9-pass iterative-min tree | 4,257 | ~9.1k (127-cmp tree, depth 7) | 9 | fewer cycles, ~6× comb area; equal semantics |
| thresholds (<<2, <<1, clamps) | 0 (comb from F) | ~200 | 0 (same-cycle) | pure shift + 2 max/min muxes |
| FSM + counters | 3+2+5+4 = 14 | ~150 | 1 | table-driven, includes pulse regs |
| control (window pointer, pass counter, warmup flag) | ~20 | ~120 | — | |
| **TOTAL (A1)** | **≈ 4,370 FF** | **≈ 2.1k gates** | 128/frame | |

vs baseline 87 FF / 2148 generic cells: +~4.3k FFs (window memory dominates — 91% of the delta),
comb modest. Area impact sky130-HD: FF-dominant, estimate +15k–25k µm² (≈1.4–1.9× baseline core
37.7k µm² @10B.1 mapping scales). Mitigation options WITHOUT semantic change:
(i) 128×31 register-file macro instead of flops; (ii) clock-gate the ring shift (frame-rate
activity, duty already 1/256); (iii) drop full ring in favour of A2 only if FF pressure dominates.
Any change must re-pass `tests/test_r2_bitexact.py` X-series equivalence.

> **Phase 10B.11 measured correction (docs/phase-10b.11-sky130-results.md).** The 1.4–1.9× area
> band is FALSIFIED: routed SKY130A fd_sc_hd gives ~30.0k stdcells / ~307k µm² stdcell area vs
> the baseline's 2,721 / 23,641 µm² — ~11× cells, ~13× area (sequential alone 95.8k µm²; the FF
> count estimate 4,370→measured 4,505 was right, but per-FF area in hd cells and the ~7.7k repair
> buffers put the area multiplier far above the planning band). Register-file/SRAM substitution
> (item i) is now the only semantics-free lever of the required magnitude.

## 2. Critical path

Frame boundary burst (128-cycle window): per-cycle path = 31-bit compare + 31-bit mux (9-deep
worst) → depth ~2–3 logic levels per stage, no carry chains beyond an adder-equivalent — well
below the baseline's existing 43–75-net squarer→acc→compare path (10B. timing analysis: closes
at 50 ns baseline / advanced closes 100 ns). The FSM path adds one max/mux (thr_on) in front of a
2-bit compare — shorter than the baseline quiet path. Expected critical path: UNCHANGED
(squarer/accumulator), no new timing risk at audio frame cadence.

> **Phase 10B.10 measured correction (docs/phase-10b.10-synthesis-results.md).** With the
> insertion network implemented combinationally per cycle (one ring element inserted per cycle),
> Yosys `ltp -noff` gives r2_tracker = 170 cells — ~3.8× the energy path (45) and the NEW critical
> path; the "UNCHANGED" claim did NOT hold. At audio-rate clocks (1 sample/clk, 16 kHz ⇒ 62.5 µs
> period) the margin remains ≥4 orders of magnitude; throughput is cycle-budget-bound (128 ≤ 256,
> proven), not gate-depth-bound. The ~2.1k comb estimate is 4.3× LOW (measured ≈9.0k cells).
> None of this changes functionality or the acceptance conclusions.

## 3. Interface & timing (spec §7 — mirrors frozen baseline handshake; nothing assumed beyond it)

- Inputs: `clk, rst_n (sync, active-low), sample_valid, pcm_sample[15:0] signed` — identical
  handshake to `rtl/pcm_vad.sv`; continuous frame input allowed (samples back-to-back);
  `sample_valid=0` preserves frame state (baseline-verified behaviour; test E3).
- Frame event: one-cycle `frame_valid` every 256 valid samples; outputs registered on the same
  edge: `frame_energy[30:0]` (diagnostic), `speech_active`, `speech_start`, `speech_end`
  (1-cycle pulses; end at RELEASING entry per state-machine §2).
- Debug ports (optional, recommend keeping): `floor[30:0]`, `thr_on[32:0]`, `thr_quiet[23:0]`,
  `state[2:0]` — used by cocotb differential harness.
- Pipeline latency: energy frame→decision 0 extra frames (all combinational within the frame
  boundary cycle); window maintenance is time-multiplexed DURING the following 256-sample
  interval — **zero added output latency**. No backpressure needed: the design consumes exactly
  128 of the 256 inter-frame cycles (A1); stall impossible at audio rate.
- Reset: outputs 0, state LISTENING, window count 0, F/thr as fixed-point spec §4; first frame
  decision at sample 256. Warm-up behaviour (frames 0–7 init floor) is a TESTED output contract
  (tests 2a/2b, 1c/1d) — RTL must not preload the window.

## 4. Feasibility conclusion

A1 fits the audio-cadence budget with 2× cycle margin, no DSP, no SRAM macro requirement (can use
FFs), critical path unchanged. Resource delta is FF-dominated (+~4.3k) — acceptable for a VAD
core at this scale, with macro/register-file substitution paths. RTL implementation phase is
**unblocked** (subject to user go-ahead): block diagram above = 5 RTL modules (energy reused,
tracker, thresholds, FSM, ctrl). SPEC BLOCKERS: none (all semantics pinned by tests); R1-style
rise-gate deliberately excluded (§6/§9).
