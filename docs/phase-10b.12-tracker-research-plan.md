# Phase 10B.12 — R2 Tracker Microarchitecture Research (PLAN ONLY — no implementation)

Status: **SUPERSEDED by Phase 10B.12R architecture audit** (`docs/phase-10b.12r-architecture-audit.md`).
This document is retained as the original proposal record; its A/B/C feasibility claims and the
area/timing priority were corrected by the audit after formal analysis of the loop-carried
insertion recurrence and the 125 ns full-corner signoff baseline. In particular:
- **C is REJECTED** (original "pure retiming, +~100 FFs, tt ~15–20 ns" was wrong: `L_next=insert(rd_val,L)`
  is loop-carried ⇒ II=S; S=2 has +279 FFs and 0 cycle margin, S≥3 exceeds the 256-cycle frame,
  II=1 requires S independent contexts + exact merge; net routed area would INCREASE).
- **B is REJECTED** on area grounds (exact parallel order-statistic networks explode comb ~9×–16×
  or add 1–3k FFs; the current 125 ns baseline already closes all 9 corners).
- **D (22-bit energy) is REJECTED** as not bit-exact (legal all-−32768 PCM gives E=2³⁰, 256×
  beyond 22 bits; 22-bit saturation/truncation changes `floor` from frame 8).
- **A stays REJECTED** (stock sky130 SRAM macros 190.7k–284.5k µm² > ring FF area).
- Objective corrected to **routed area reduction** at the already-closed 125 ns baseline;
  see the audit's §5 for the only remaining semantics-preserving macro route (compiled 128×31 SRAM).
NO RTL under `rtl/` was modified, NO candidate implemented, NO new LibreLane runs; heldout-v2 SEALED.

---

Original proposal (for historical trace only; do not act on its superseded claims):
Baseline facts cited below come from Phase 10B.10 (generic synth: 13,529 cells / 4,509 FFs /
tracker ltp 170) and Phase 10B.11 (SKY130A routed: 4,505 seq cells = 95,836 µm² sequential area;
~90% of the 1000 worst-path endpoints terminate inside r2_tracker — ring `win` + insertion table
`L`). All candidate work lives in NEW files (rtl/candidates/, tests/candidates/,
docs/phase-10b.12-*) and must clear the SAME equivalence gate as 10B.10 before any merge.

## 0. The problem statement (what each direction must actually fix)

Measured facts (10B.10/11):
- The frozen R2 tracker = per-frame full rescan: 128×31 ring FFs + one combinational 9-deep
  insertion network evaluated once per ring element over a 128-cycle burst.
- Its decision cone floor_new→r2_thrs→FSM comparators must complete in ONE clock
  (same-frame causality, spec §7), and the burst itself is a 170-level combinational chain.
- SKY130A fd_sc_hd: tt setup closes ~40 ns, ss ~116 ns+ (11R re-measuring at 125 ns). Audio rate
  (62,500 ns/frame @16 kHz) is met with >500× margin; the PPA pain is AREA (ring = 84k–96k µm² of
  FFs, 12.9× the baseline design) and the ss-corner closure, NOT functional throughput.
- Throughput is NOT a constraint at audio rate: burst 128 ≤ 256-cycle interval already has 2×.
  So "reduce cycle count" is a means (to pipelining/area/clock headroom), never an end.

## 1. Direction A — SRAM macro ring (replace 128×31 flops)

SKY130A reality (measured from the PDK this repo is pinned to, libs.ref/sky130_sram_macros):

| macro | bits | LEF size µm² | vs ring FFs (~95,836 µm² seq, ring portion ~84.5k) |
|---|---:|---:|---|
| sky130_sram_1kbyte_1rw1r_32x256_8 | 32×256 = 8,192 | **190,713** | 2.0–2.3× BIGGER |
| sky130_sram_1kbyte_1rw1r_8x1024_8 | 8,192 | 203,273 | ~2.2× BIGGER |
| sky130_sram_2kbyte_1rw1r_32x512_8 | 16,384 | 284,537 | ~3.0× BIGGER |

**FINDING: with the stock macros, direction A LOSES ~95k–190k µm² of area** — the window needs
only 3,968 bits and the smallest 1-kbyte macro is already 2× the ring's FF area. A is therefore
NOT an area play at this size. It could still matter IF the FF→macro swap removes the timing
cone — but it does not: the rescan still reads one word/cycle out of SRAM through the same
9-deep insertion network (170-level chain unchanged; SRAM adds its own access-time in front).
Verdict to state honestly in feasibility: **A is predicted net-negative (area ↑, depth unchanged)
unless a small/custom macro (single-port, 32b×128, compiled) exists — sky130 has no such
macro; OpenRAM-generated macros would be a different (heavy) toolchain path.** Keep as
documented-rejected after review unless user overrides. If analyzed anyway: 7-point template §4.

## 2. Direction B — hierarchical min-tracker (reduce the 128-item scan depth)

Goal: shrink the per-cycle combinational cone below the 9-deep insertion cascade without changing
f(multiset)→k-th. Candidate shapes to evaluate (research, not chosen):

- B1 two-level tournament: 128 items → 16 groups × local 9-smallest (one 9-deep network per
  group, TIME-MULTIPLEXED across 16 cycles of the 128-cycle burst) → final merge of 16×9=144
  candidates through a second smaller network. Worst cycle depth ≈ one 9-deep insertion (same
  170) UNLESS groups are pipelined across cycles — must show the depth actually drops, else B
  fails its own premise. Candidate fix: reduce per-cycle insertion width to 4 with 2-cycle
  stages; analyze whether the multiset semantics survive staging (they do iff staging is a pure
  function of the window — like 10B.10's rescan; any incremental state reopens the k-th/eviction
  non-closure hole that killed the 10B.9 incremental-list idea).
- B2 log-domain bucket histogram (10B.9 Option B): exact k-th only with per-bucket small lists;
  bounded update depth; but eviction needs per-value FIFO aging — HIGH semantic risk; the
  verification-plan already tagged it "approximation candidate only".

Hard constraints inherited: duplicates counted, append-then-evict-oldest, warm-up frames 0..k
hold FLOOR_INIT, F updates only when len>k. Any deviation = algorithm change = re-baseline the
whole equivalence suite and bump spec version (forbidden silently).

## 3. Direction C — pipelined tracker (cut the one-cycle cone, keep semantics)

Move the 170-level cone across 2–4 pipeline stages WHILE PRESERVING per-frame k-th of the
post-append window (spec §7 same-frame causality). Key sub-problems to analyze:

- The burst (128 cycles) has slack: 128 ≤ 256. Pipeline the insertion network internally
  (stage after 4–5 of the 9 compare-select levels) — the BURST latency grows by ~(S−1) cycles
  (must stay ≤ 256−128 spare; with S=3, 130 ≤ 256 still 2×→1.97× margin — compute), but the
  DECISION for frame t arrives (S−1) cycles later → frame_valid moves to 128+(S−1) cycles after
  energy_complete. **This is a latency change, NOT a semantics change, IFF floor(t), thr(t) and
  the FSM step still use exactly E_0..E_t and E(t)** — the harness alignment must shift with it
  (10B.10 harness already waits on done; done becomes decide+(S−1)).
- Registering floor_new (vs combinational) at pipeline drain — the value must be the k-th of the
  frozen post-append window, not of a window polluted by frame t+1's append: append happens at
  cycle 256 while the burst of frame t ends ~128+S; disjoint windows — PROVE by cycle ledger.
- Throughput forensics (overflow_sticky, max_busy_cycles) must extend to pipeline occupancy
  (a second sticky bit: drain-when-load).

C is predicted the best effort/benefit: directly attacks the 170-level tt≈40 ns → tt≈15–20 ns,
no area change, no SRAM, semantics preserved (latency only). But it changes the frame_valid
phase — flag for user: spec §7 says "threshold freshness from window ALREADY CONTAINS E(t)"
(latency-neutral today); pipelining keeps that property per-frame but adds intra-frame delay.
Requires its own acceptance re-run of X-series + 919 differential + formal (P1–P8 unchanged
except done-cycle shift).

## 4. Per-direction analysis template (mandatory for each A/B/C, user review before coding)

1. Storage bits & mapped area: FF bits vs macro area with PDK LEF numbers (A has them above).
2. Update latency & throughput: cycles/frame ledger vs 256 budget; new worst-case overlap margin.
3. Worst combinational path: yosys ltp on the candidate (expect: report per sub-module) BEFORE
   any mapping; map to SKY130 only after generic passes.
4. Continuous-stream state consistency: extend 10B.10 overflow/drain sticky-bit method; the
   frame-level + top-level differential tests become the acceptance (0 diffs on 919).
5. Reset/warm-up/duplicate/eviction: reuse golden tests 2a/2b/3a–3g shapes; multiset k-th
   (duplicates), evict-after-append, len≤k freeze — all re-proven per candidate.
6. Bit-exactness vs model/r2_bitexact.py: X1/X2 equivalents for the candidate stream (the model
   stays the oracle; a candidate that changes floor(t) by even 1 frame fails).
7. SKY130A cost: full LibreLane routed runs at 20/50/100 ns (+closure bracket) of the candidate;
   report area/seq/comb/repair/tt/ss WNS vs the frozen R2 numbers, same extractor JSONs.

## 5. Comparison framework + pre-registered expectations (to be validated or falsified by data)

| direction | area | tt closure | risk to semantics | effort |
|---|---|---|---|---|
| A SRAM ring | ↑↑ (190,713 µm² min macro > ring FFs) | ~unchanged (cone not removed) | LOW if wired right, but pointless on this PDK | MED (macro integration) |
| B hierarchical | ~flat–↓ (if L table shrinks) | target −30–50% depth; UNPROVEN the depth falls | MED-HIGH (staging = new incremental state) | HIGH |
| C pipelined | +S×31×9 ≈ +100 FFs (negligible) | depth/STAGE ≈ 170/S → tt ~15–20 ns (S=3) | LOW (pure retiming within burst; latency shifts) | MED |
| (baseline) | 4,505 seq / 307k µm² stdcell | tt ~40 ns, ss ~116–125 ns | — | — |

Decision gates after review: (i) is audio-rate timing already sufficient (yes, >500× margin) —
then B/C only serve integration (multi-channel/oversampling/faster product clock); (ii) area is
the true pain — none of A/B/C fixes it except SRAM, which THIS PDK prices badly → an
additional direction D (halve ring width: store 22-bit truncated energies ONLY as a research
variant with explicit re-validation) may be proposed at review time, not implemented here.

## 6. Execution order if approved (not started)

1. Candidate RTL in rtl/candidates/r2_tracker_{A,B,C}.sv + golden-parity cocotb (frame-level
   first, mirroring test_r2_core method) — freeze on 0 diffs.
2. Top-level continuous-stream differential + throughput forensics (extended drain checks).
3. Generic synth ltp/cell comparison → SKY130A mapped runs only if generic wins.
4. Formal P1–P8 re-instantiation on the candidate harness.
5. Report + roadmap; merge into rtl/r2_vad.sv ONLY as a user-approved new spec version.

## 7. What is NOT allowed

- Touching frozen rtl/pcm_vad.sv, model/r2_bitexact.py, event_metrics_v2.py, the 10B.8 registry,
  or heldout-v2 (SEALED; re-verify 25e6dd39… at every session open).
- Re-defining thresholds, k, W, OF/H/RC, or the k-th semantics to make PPA look better (gates
  never move to results — repo rule since 10B).
- Presenting generic-synth or estimated numbers as mapped PPA.
