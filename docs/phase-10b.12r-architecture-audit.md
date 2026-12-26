# Phase 10B.12R — Tracker Architecture Feasibility Audit (research only)

Status: **PARTIALLY SUPERSEDED by Phase 10B.12R.1** (`docs/phase-10b.12r.1-pipeline-correction.md`).
This document is retained as the historical 12R audit record; its §1–§3 rejection of C was based on
an INCORRECT dependency claim (`carry[p]` does NOT depend on `L[p..8]`; from the recurrence
`carry[i+1]=max(carry[i],L[i])`, `carry[p]=max(x,L[0..p-1])`). The state-partitioned pipeline has
II=1 (129–130 cycles/frame), needs only +33 FFs (~+0.7k µm²), and is analytically feasible —
but RTL bit-exactness, throughput forensics, and routed area benefit remain UNVERIFIED; C is
**NOT approved for implementation**. §4's B3 comparator count (4,480) was also WRONG: the full
128-input bitonic sorting network has **1,792** comparators (`n(n+1)/2 · N/2 = 28·64`). A/B/D
rejections and the §5 area-first objective remain valid. See 12R.1 for the corrected proofs,
cycle ledger, area estimate, B3 count, and E2 evidence checklist.
No RTL modified (SHA `260983b1…` pre/post), no heldout access (SHA `25e6dd39…`), no frozen model
changed, no new LibreLane runs during 12R or 12R.1.

---

Original 12R audit (historical record; §1–§3 and §4's B3 count corrected above):

## 0. What the real objective is (§5)

The 125 ns baseline ALREADY closes all 9 corners (setup+hold) with DRC/LVS/XOR/antenna = 0.
Therefore **the objective is routed area reduction subject to bit-exactness**, not clock speed.
A candidate that reduces depth but adds FFs/buffers without reducing mapped area is a regression
against the stated priority. At 16 kHz audio cadence (62,500 ns period, burst 128 ≤ 256 cycles)
all corners have >500× timing margin; optimizing for a 20 ns clock is optimizing a non-problem.

Measured 125 ns area coefficients (from `analysis/asic/phase-10b.11/r2_125ns.json`, used for
all estimates below):
- 4,505 `sky130_fd_sc_hd__dfxtp_2` = **95,823.2 µm²** ⇒ **21.27 µm² per FF** (mapped+signed-off).
- 7,511 timing-repair buffers = **72,358.1 µm²** ⇒ **9.63 µm² per buffer**.
- Total stdcell 303,376 µm² = seq 95,823 + comb 117,379 + repair 72,358 + clock 8,446 + fill/tap
  excluded (fill 39,027 not in stdcell; tap 6,050 separate class).
- Core 427,310 µm² / die 450,722 µm², utilization 0.710 (fixed floorplan across all four runs).

## 1. Corrected direction C — loop-carried dependency in the insertion recurrence (§1)

Actual RTL (`rtl/r2_vad.sv:182–193, 230–251`):

```
carry[0] = rd_val;                         // rd_val = win[scan]
for i = 0..8:
    if (carry[i] < L[i]) { L_next[i] = carry[i]; carry[i+1] = L[i]; }
    else                 { L_next[i] = L[i];     carry[i+1] = carry[i]; }
// on every running cycle: L <= L_next; scan <= scan + 1
```

**Formal recurrence**: let `L(t) = (L0..L8)(t)` be the registered 9-entry table at the start of
burst cycle t, and `x(t)=win[scan(t)]`. Then `L(t+1) = F(x(t), L(t))` where, for each stage i,
`L_next[i]` depends on `L[0..i](t)` and `x(t)` (because `carry[i+1]` propagates from `x(t)`
through stages 0..i). In particular `L8(t+1)` depends on ALL nine entries of `L(t)`.

**Loop-carried dependency graph (single context)**: one edge `L(t) → L(t+1)` per cycle for every
entry `i ≥ 0`. Retiming by inserting S pipeline stages along that edge raises the **minimum
initiation interval (II) to S** for a single state context: a new element `x(t+1)` cannot be
consumed until the previous `L(t+1)` is available, which takes S clock cycles. Inserting registers
does NOT create one-element-per-cycle throughput — it directly divides throughput by S.

Rigorous boundary case (one cut at position p in the 9-stage chain, 2 stages): the cut must carry
`carry[p]` AND `L[p..8]` (the tail table the second stage compares against). `L[p](t+1)` depends
on `L[0..p](t)` and `x(t)`, while `carry[p](t+1)` depends on `L[p..8](t)` and `x(t)` — every
stage's registered table is read back the next cycle, so a single table cannot accept a new ring
element every cycle: **II ≥ 2 even for a single cut**, consistent with II = S. Cutting after all
9 stages (S=9) gives II=9. A cut that omits any `L[i]` or `carry[p]` loses the exact k-th state.

| S (pipeline stages) | min II (1 context) | elements/cycle | cycles for 128 elements | ≤ 256-cycle frame? | extra data FFs (9×31 per boundary) |
|---:|---:|---:|---:|---|---:|
| 1 (baseline) | 1 | 1 | 128 | **YES (2× margin)** | 0 |
| 2 | 2 | 0.5 | **256** | **NO MARGIN** (exact equality; any control/valid overhead or 1-cycle drain breaks it) | **+279** (1 boundary) |
| 3 | 3 | 0.33 | 384 | **NO** | **+558** (2 boundaries) |
| 4 | 4 | 0.25 | 512 | **NO** | +837 |
| 9 (full serial) | 9 | 0.11 | 1152 | **NO** | +2,232 |

Interleaving to recover II=1 requires **S independent contexts**: S copies of the 9×31 table
(`L`), plus S independent scan counters, valid bits, and stage credit/rotating pointers. That is
exactly `S × 9 × 31 = 279·S` data FFs total:
- S=2: 558 data FFs (+279 over baseline), 2 contexts alternating even/odd ring elements; each
  context computes k-th of a DIFFERENT partial subsequence — merging two sorted 9-lists to get
  the exact 9th smallest of the union is a NEW comparison/merging network (not simply taking
  `L[8]` of one context), adding depth back. **A naive S=2 interleaving is NOT bit-exact.**
- S≥3: 837+ data FFs (+558+), merge of 3+ 9-lists even more expensive, and context scheduling
  must still finish before frame t+1's load at cycle 256.

**Append/load overlap & lost-update ledger**: baseline `overflow_sticky` (rtl/r2_vad.sv:210)
asserts `load && running` never occurs because burst ≤ 128 < 256. For C:
- S=2 single-context: burst = 256 cycles = load-to-load distance. The decision of frame t is
  produced at the SAME cycle frame t+1's `energy_complete` arrives (or later with drain/valid),
  so `floor(t)` and `thr(t)` are not yet registered when frame t+1's append occurs → **same-frame
  causality violation or lost update unless append is stalled**, which breaks the 1-sample/clk
  input contract. Therefore C with S=2 is **NOT viable** as a strict single-context pipeline.
- S≥3: arithmetic impossible (384 > 256); `overflow_sticky` would fire on every frame.
- Interleaved multi-context: viable ONLY with a proven 9-list merge (S contexts), rotated
  context pointers, per-context valid bits, and a cycle ledger showing all S contexts complete
  before cycle 256 AND that the merge output equals `sorted(win)[8]` — equivalent to direction B's
  hierarchical exact order-statistic problem, not a "free" retiming.

**C verdict (corrected): the 10B.12 claim "pure retiming, +~100 FFs, tt ~15–20 ns" was WRONG.**
A linear pipeline of the loop-carried recurrence has II=S; S=2 costs +279 FFs and consumes the
entire 256-cycle budget with zero margin (invalid under same-frame causality); S≥3 exceeds the
frame interval; II=1 requires S independent contexts plus an exact merge network. C is
**REJECTED as a simple pipeline retiming**; any viable version collapses into the B hierarchical
exact-merge problem (§3).

## 2. Corrected area estimate (§2)

Concrete pipeline boundary example from the task (two boundaries across 9×31 table):
- Two boundaries ⇒ 3 pipeline stages, each holding a 9-entry 31-bit table = `3 × 9 × 31 = 837`
  data FFs, i.e. **+558 data FFs** over baseline's 279 `L` FFs (equivalently 2 boundaries ×
  279 = 558 extra FFs). Plus per-stage valid/credit bits, `scan`/`sc`/`burst_total` duplicates,
  and reset/enable logic (≈ +20–40 FFs control, estimate).
- **Additional FF area estimate**: 558 × 21.27 µm²/FF ≈ **11,868 µm²** (control ~400–850 µm²,
  so ≈ **12.3–12.7k µm²** total sequential increase).
- **Repair buffer offset**: by shortening the longest single-cycle path (170 ltp → ~170/S),
  timing-repair buffers could fall. The theoretical maximum if ALL 7,511 repair buffers were
  removed is 7,511 × 9.63 ≈ **72,358 µm²**. That is an unrealizable upper bound: 7,511 buffers
  also serve slew/fanout/congestion, and 10B.11 showed repair buffer counts barely changed
  between 100 and 125 ns (7,506 → 7,511) even when setup slack moved +17.8 ns. Measured
  sensitivity: ~0 buffers removed per 17.8 ns slack improvement ⇒ estimated repair-buffer
  saving from C's depth cut ≈ **0–500 buffers = 0–4,800 µm²**, far below +12.3k µm² sequential cost.
- **Net routed area change estimate for C: +7.5k to +12.7k µm² INCREASE** (i.e. ~+2.5–4.2%),
  NOT "negligible". Plus C is not viable under the cycle ledger (§1). Explicitly refuted.

## 3. Re-evaluated direction B — can a genuinely parallel order-statistic architecture cut depth?

The 10B.12 "time-multiplexed local 9-smallest" B1 retained the same 9-level insertion depth and
added staging state ⇒ rejected. The correct question (§3) is whether a **stateless, per-frame
parallel selection network** computes `sorted(win)[8]` with lower combinational depth than the
9-deep insertion cascade, without incremental k-th tracking.

Facts from the recurrence: the output is `FLOOR = kth_smallest(win, k=8)` over up to 128
31-bit values, duplicates counted. It is a pure function of the post-append window — this is
the property that makes 10B.10 bit-exact. Any architecture that computes this pure function
within the burst is semantically valid (warm-up `len≤k` keeps FLOOR_INIT; eviction is FIFO in the
ring; duplicates counted by value-comparison, not by distinct values).

Options and depth/area trade-offs (ESTIMATES, generic-gate reasoning — no RTL/mapping):

| option | exact k-th? | depth vs baseline 170 ltp | FF / area vs baseline 4,505 seq | fatal issue |
|---|---|---|---|---|
| B1 time-multiplexed local 9-list | only with cross-group merge | **same 9-level insertion** | + staging FFs | fails its own premise (10B.12 rejected) |
| B2 9-pass iterative-min (remove min 9×) | yes (remove-min tree: 127 cmps × 9 passes) | 9 × (7-level tree) ≈ 63 levels IF fully parallel 9 passes; or 127-cmp tree depth 7 per pass, 9 cycles | ~ +0–300 FFs (min-tree registers), **~9× comb** (1,143 31-bit cmps vs 9×31 insertion) | **~9× comb area** — at 306k µm² routed with 117k comb, ~+1M µm² comb is a massive area regression |
| B3 parallel sorting network (e.g. bitonic 128→top-9, 31-bit) | yes (duplicates counted) | ~O(log²128) comparator stages ≈ 28–49 levels, fully parallel per frame | ~0 extra FFs (ring only) | **~thousands of 31-bit comparators** (bitonic 128 = ~4,480 comparators); area far worse than B2 |
| B4 exact order-statistic via 32-bin log/histogram + exact tie lists | yes ONLY with exact per-bin sorted lists + FIFO age per entry | ~3–6 levels (count + prefix on 31-bit bins) | **+~128×7 age bits + bin lists ≈ +1–3k FFs** | 10B.9 Option B flagged "approximation candidate only"; exact multiset + FIFO eviction requires full per-entry age storage, collapsing back toward a ring |

**B verdict (corrected): no examined exact parallel order-statistic network reduces routed area.**
All exact depth reductions trade a 9×31 insertion network (~279 FFs + ~9.0k generic comb) for
~9×–16× more comparators (B2/B3) or ~1–3k extra FFs + complex bin lists (B4). Since the
objective is AREA (§5) and 125 ns ALREADY closes all corners, **B is REJECTED on area grounds**
even where it could lower depth. The only plausible exact depth-vs-area win would need a
purpose-built 9-element median/order-statistic cell library macro — not available in sky130_fd_sc_hd.

## 4. Direction D — 22-bit energy representation range proof (§4)

Input contract (frozen): `pcm_sample` signed 16-bit, −32768..32767; `FRAME_LEN=256`;
`E = (Σ x_i²) >> 8`, 31 bits, **E_max = 2³⁰ = 1,073,741,824** (legal all-−32768 frame,
MEASURED from `model/r2_bitexact.EnergyAccum`: bit_length 31). A 22-bit representation holds
at most `2²² − 1 = 4,194,303` — a **256×** shortfall vs the legal maximum. DEV corpus maxima
do NOT define the legal input range; the input contract does.

**Counterexample (MEASURED, legal PCM only)**: nine consecutive all-−32768 frames (E=2³⁰)
followed by quiet frames, run through frozen `model/r2_bitexact.R2Vad`:

| frame | 0..7 | 8 | 9 | 10 |
|---|---|---|---|---|
| exact `floor` | 1,000,000 (warm-up) | **1,073,741,824** | 1,073,741,824 | 1,073,741,824 |
| 22-bit SATURATE (`min(E,2²²−1)`) | 1,000,000 | **4,194,303** ✗ | 4,194,303 ✗ | 4,194,303 ✗ |
| 22-bit TRUNCATE (`E & (2²²−1)`) | 1,000,000 | **0** ✗ | 0 ✗ | 0 ✗ |

Both obvious 22-bit mappings change `floor` from frame 8 onward (×256 error or ×2³⁰ error), and
`floor` feeds `thr_on`/`thr_quiet` and the FSM — so `speech_active` can also differ. No lossless
22-bit representation exists because the legal input set produces 31-bit energies.

**Is there a provably safe range restriction?** Only by CHANGING the input contract (e.g. limit
PCM to |x| ≤ 2048 ⇒ E ≤ (2048²·256)>>8 = 2²² = 4,194,304 — still 1 LSB over 22 bits! —
so |x| ≤ 2047 ⇒ E ≤ 4,190,209 < 2²²), which would violate the frozen signed-16-bit contract and
is forbidden. **D is REJECTED as a bit-exact optimization.** Its naive FF saving (128×(31−22)
= 1,152 FFs ≈ 24,503 µm² @21.27 µm²/FF) is unattainable without breaking bit-exactness; do not
credit it.

## 5. Recommended next candidate and verification gates

Given §5's objective (routed area ↓, bit-exactness preserved, 125 ns already closed), all four
directions A/B/C/D are **REJECTED as originally framed**:
- A: stock SKY130 SRAM macros are 190,713–284,537 µm² vs ring FF ~84.5k µm² (10B.12 MEASURED
  from PDK LEF) — area loss, no depth win.
- B: exact parallel order-statistic networks explode comb (~9×–16×) or add 1–3k FFs — area loss.
- C: loop-carried II=S ⇒ no viable single-context pipeline inside 256 cycles; interleaving +
  merge collapses into B; area INCREASE +7.5–12.7k µm².
- D: 22-bit truncation provably NOT bit-exact on legal signed-16-bit input.

The **only** semantics-preserving area lever identified with a positive expected routed-area
benefit is **E: reduce the ring's stored data width WITHOUT loss of k-th semantics** — NOT by
truncating energy (D), but by exploiting redundancy in the ring representation that stays exact
for all legal inputs. Two genuinely exact candidates to analyze before proposing RTL:

1. **E1 — register-file grouping of `L`/`L_next`: ~0 upside (do not pursue).** The RTL declares
   `L` and `L_next` (rtl/r2_vad.sv:160–162), but Yosys merges `L_next` directly into `L`'s D
   pins: the routed 4,505 seq count = 3,968 ring + **279** `L` + ~258 control, so no redundant
   FFs exist. Rewriting `L` as a register file cannot remove storage.
2. **E2 — replace 128×31 FF ring with a compact custom/compiled single-port SRAM covering
   128×31 = 3,968 bits** (OpenRAM-generated ~20–40k µm² class, ESTIMATE, must be compiled and
   measured against stock macro sizes; NOT the stock ≥190k µm² macros). This is the only route
   that can remove ~84.5k µm² of ring FF area while keeping bit-exactness and the exact rescan
   loop (read rate 1 word/cycle is within SRAM capability). Requires a macro-generation flow
   not yet present in this repo.

If the user wants a **zero-macro, low-risk** option, the honest conclusion is: the current
4,505-FF ring is already near the practical minimum for an exact 128×31 multiset k-th on
sky130_fd_sc_hd; no A/B/C/D variant justifies an RTL change. Recommended decision: **do not
implement A/B/C/D; evaluate E2 (compiled 128×31 SRAM macro) only if an area target <300k µm²
stdcell is a product requirement.**

### Verification gates for ANY future area candidate (pre-registered)
1. `rtl/` frozen file untouched until a new spec version is approved; candidate RTL in
   `rtl/candidates/` with standalone cocotb.
2. Bit-exact vs `model/r2_bitexact.py`: 919 dev recordings frame-by-frame 0 diffs on
   floor/thr/state/counters/pulses, plus legal-input extreme frame E=2³⁰ (the §4 counterexample).
3. Top-level continuous-stream throughput ledger: `overflow_sticky=0`, burst ≤ frame interval,
   no lost update; same-frame causality preserved (or formally re-derived).
4. Generic synth ltp/cell & FF count comparison (Yosys 0.52/0.62 baseline: 13,529/13,630 cells,
   4,509 FFs, tracker ltp 170).
5. SKY130A routed at 125 ns (the established full-corner clean point) with the same config,
   comparing stdcell count, sequential area, timing-repair buffers, net routed area, all 9 corners
   — area must actually DROP; depth-only wins are rejected per §5.
6. heldout-v2 stays SEALED; no gate/threshold adjustment to make results pass.

## 6. Evidence ledger (all traceable)
- `rtl/r2_vad.sv:171–252` (insertion recurrence, ring, scan, overflow_sticky), `:43–80` (energy).
- `model/r2_bitexact.py` (`EnergyAccum`, `R2Vad`) — §4 counterexample executed against it.
- `analysis/asic/phase-10b.11/r2_{20,50,100,125}ns.json` — MEASURED 125 ns area coefficients.
- `docs/phase-10b.11-sky130-results.md` — 4-scenario routed PPA, 1000-path endpoint census.
- `docs/phase-10b.12-tracker-research-plan.md` — original (now superseded) A/B/C plan.
- PDK `sky130_sram_macros/lef/*.lef` — stock macro sizes (MEASURED).
