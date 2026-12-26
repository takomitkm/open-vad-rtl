# Phase 10B.12R.1 — Corrected Pipeline Feasibility Review (research only)

Status: **COMPLETE — correction to Phase 10B.12R §1–§3 and §4.** No RTL modified
(`rtl/r2_vad.sv` SHA `260983b1…` pre/post), no frozen model change, no LibreLane run,
no heldout access (SHA `25e6dd39…`), no E2/OpenRAM work. Baseline `cae8ce0` = origin (0/0).

> **⚠ SUPERSEDED IN PART by Phase 10B.12R.2 — see `docs/phase-10b.12r.2-proof-corrections.md`.**
> Four claims in THIS document were corrected there (history below preserved verbatim, do not
> cite the original wording without the 12R.2 fix):
> 1. **Theorem 1 proof (§1.2)** — the "dominating / monotone replacement" prose argument is
>    replaced by an **exact multiset conservation** proof
>    (`H ∪ {x} = H' ∪ {c}`, telescoping to `H(0) ∪ {x(0..N−1)} = H(N) ∪ {c(0..N−1)}`).
> 2. **Post-drain tail is `T(N+1)`, not `T(N)` (§1.2)** — drain cycle N consumes `c_reg(N)=c(N−1)`,
>    so the completed tail after the drain edge is
>    `T(N+1) = Sort_{9−p}({c(0..N−1)} ∪ SENTINEL^{9−p})`; the "`T(N) = Sort_{9−p}({c(0)..c(N−1)})`"
>    line below and the `Sort_9(H(N) ∪ T(N))` claim are off by one cycle (off-by-one confirmed
>    numerically: the pre-drain form gives a wrong k-th).
> 3. **Final k-th extraction (§2, §3)** — `floor_new = max(H[p−1], T(N+1)[8−p])`, i.e. **one
>    31-bit comparator + one 2:1 mux**, NOT the "~8 compare levels / 9-element merge / ~30 cells /
>    ~250–400 gates" top-of-9 network stated below.
> 4. **`max_busy_cycles` (§6 gate 4)** — per `rtl/r2_vad.sv:205–212` it records `cnt_new` at the
>    load edge (= PLANNED burst length), not measured busy cycles; a separate TB counter is
>    specified in 12R.2 §5.
> The cycle ledger counts (129/130) are unaffected; 12R.2 §4 gives the exact per-edge schedule
> (schedules A/B) that supersedes the prose here.

## 0. What 10B.12R got wrong (explicitly preserved, not silently rewritten)

10B.12R §1 claimed `carry[p]` depends on `L[p..8]` and concluded `II = S` for a single context,
rejecting C. **That dependency claim was FALSE.** Reading the exact recurrence
(`rtl/r2_vad.sv:182–193`):

```
carry[0] = rd_val;                        // x(t)
for i = 0..8:
    if (carry[i] < L[i]): L_next[i]=carry[i]; carry[i+1]=L[i]
    else:                 L_next[i]=L[i];     carry[i+1]=carry[i]
```

Unrolling: `carry[i+1] = max(carry[i], L[i])`, therefore

> **`carry[p] = max(x(t), L[0], …, L[p-1])` — depends ONLY on `x(t)` and the HEAD partition
> `L[0..p-1]`, never on `L[p..8]`.**

The tail `L[p..8]` receives `carry[p]` as its insertion value. Hence a **state-partitioned
2-stage pipeline** can process `x(t)` in stage 1 (head update + `carry[p](t)`) and
`carry[p](t−1)` in stage 2 (tail update) concurrently on DIFFERENT input elements, with **II=1**
(one ring element per cycle), NOT II=S. All 10B.12R conclusions derived from `II=S` (C rejected
for 384/1152 cycles, +279/+558 FFs, net +7.5–12.7k µm²) are **WITHDRAWN** and replaced below.

## 1. Formal state-partitioned pipeline and cycle-indexed invariant

### 1.1 Architecture (cut after entry `p`, 1 ≤ p ≤ 8)

Define the ascending (nondecreasing) 9-entry table with sentinel `SENTINEL = 31'h7FFF_FFFF >
2^30` (max legal E). Let `x(t) = win[scan(t)]` be the ring element read at burst cycle t,
`t = 0..N−1`, `N = cnt ≤ 128`.

State registers:
- `H(t) ∈ ℕ^p` — HEAD, entries `L[0..p-1]`;
- `T(t) ∈ ℕ^(9−p)` — TAIL, entries `L[p..8]`;
- `c_reg(t) ∈ ℕ` — registered `carry[p]` from stage 1; `c_v(t) ∈ {0,1}` — its valid bit.

Combinational stages (both evaluated in the SAME clock cycle t, on disjoint state partitions):
- **Stage 1** (depth `p` compare-select cells): `H_next, c = insert_head(H(t), x(t))`,
  where `c = max(x(t), H(t)[0..p−1])` (by the `max` recurrence above).
- **Stage 2** (depth `9−p` compare-select cells): if `c_v(t)`,
  `T_next = insert_tail(T(t), c_reg(t))` (ascending insertion into the `9−p` tail entries,
  keeping the smallest `9−p` of `T(t) ∪ {c_reg(t)}`), else `T_next = T(t)`.

Clock edge t→t+1: `H(t+1) ← H_next`, `T(t+1) ← T_next`, `c_reg(t+1) ← c`, `c_v(t+1) ← 1`.
(Reset/warm-up same as baseline: `H= SENTINEL^p`, `T= SENTINEL^(9−p)`, `c_v=0`, `floor=FLOOR_INIT`.)

### 1.2 Cycle-indexed invariant (proves exactly which prefix each partition represents)

Notation: `Sort_k(A)` = the k smallest elements of multiset A in ascending order, padding with
`SENTINEL` if `|A| < k`; duplicates counted by multiplicity.

**Lemma 1 (head partition).** For all t ≥ 0: `H(t) = Sort_p({x(0), …, x(t−1)})`.
*Proof.* Induction. Base t=0: `H(0)=SENTINEL^p = Sort_p(∅)`. Step: `insert_head` is exactly
`Sort_p(H(t) ∪ {x(t)}) = Sort_p({x(0)..x(t−1)} ∪ {x(t)}) = Sort_p({x(0)..x(t)})`. ∎

**Lemma 2 (carry).** `c(t) = max(x(t), H(t)[0..p−1]) = Sort_{p+1}({x(0)..x(t)})[p]`
(the (p+1)-st smallest of the prefix through t, 0-based index p).
*Proof.* `H(t)` holds the p smallest of `x(0..t−1)`; inserting `x(t)` into this p-list and
carrying out the largest of the p+1 elements yields exactly the (p+1)-st smallest of
`x(0..t)` (multiset semantics, duplicates counted). This is the standard streaming-insertion
k-th invariant. ∎

**Lemma 3 (tail partition).** For all t ≥ 1:
`T(t) = Sort_{9−p}( { c(0), …, c(t−2) } ∪ SENTINEL^(9−p) )`.
*Proof.* Induction. Base t=1: `c_v(0)=0` (no registered carry at cycle 0), so no carry has been
inserted into `T` and `T(1)=SENTINEL^(9−p) = Sort_{9−p}(∅ ∪ SENTINEL^(9−p))`. Step t→t+1:
at clock edge t, `c_reg(t)=c(t−1)` is valid, so stage 2 computes
`T(t+1)=Sort_{9−p}(T(t) ∪ {c(t−1)}) = Sort_{9−p}({c(0)..c(t−2)} ∪ {c(t−1)} ∪ SENTINEL^(9−p))`. ∎

**Theorem 1 (state partitions represent DIFFERENT prefixes — yet final k-th is exact).**
At cycle t, `H(t)` represents `x(0..t−1)` while `T(t)` represents carries
`c(0..t−2)` — a strictly older input prefix. Therefore `H(t) ∪ T(t)` does NOT equal
`Sort_9(x(0..t−1))` in general; intermediate `L[8]` is NOT valid in flight. After the final
element `x(N−1)` is read at cycle N−1, one DRAIN cycle N inserts `c(N−1)` into `T(N)`:

`H(N) = Sort_p(x(0..N−1))`, `T(N) = Sort_{9−p}({c(0)..c(N−1)})`.

> **[CORRECTED in 12R.2 §2 — kept verbatim for history.]** The tail line above is off by one
> cycle: drain cycle N consumes `c_reg(N) = c(N−1)`, so the invariant during the burst is
> `T(t) = Sort_{9−p}({c(0..t−2)} ∪ SENTINEL^{9−p})` and the completed tail after the drain
> edge is **`T(N+1)`**, not `T(N)`.

Claim: `Sort_9({x(0..N−1)}) = Sort_9(H(N) ∪ T(N))`.
*Proof.* Consider the standard insertion-sort recurrence over the full 9-entry table. At cycle i,
the value displaced from the head partition when `c(i)` is carried out is `c(i)` itself: by
Lemma 2, `c(i)` is the (p+1)-st smallest of the prefix `x(0..i)`, so every element of `x(0..i)`
that is strictly smaller than `c(i)` is retained in `H(i+1)` (the p smallest of that prefix),
while every element `v ≥ c(i)` is dominated by `c(i)` for the purpose of the first 9 order
statistics. Define the compressed multiset `C = H(N) ∪ {c(0)..c(N−1)}`. For every element of the
original window `x(0..N−1)`, either it survives in `H(N)`, or at the cycle its head slot was
displaced there exists a carry `c(i) ≤ v` that replaced it. An order statistic of a multiset is
monotone under replacing an element by a smaller-or-equal one, so
`Sort_9(x(0..N−1)) ≤ Sort_9(C)` componentwise; conversely `C` contains no value that was not
present in `x(0..N−1)` (every carry is a max of input elements/sentinels), so
`Sort_9(C) ≤ Sort_9(x(0..N−1))` componentwise. Hence `Sort_9(C) = Sort_9(x(0..N−1))`.
Taking the `(9−p)` smallest of `{c(0)..c(N−1)}` together with the `p` entries of `H(N)` is
exactly `Sort_9(C)` (since `H(N)`'s p entries are all ≤ every `c(i)` that ever originated from
a completed head — by construction head entries are the p smallest of the prefix). Therefore
`Sort_9(H(N) ∪ T(N)) = Sort_9(x(0..N−1))`, and `L[8]` after drain is the exact k-th. ∎

> **[CORRECTED in 12R.2 §1 — kept verbatim for history.]** This "dominating / monotone
> replacement" argument is informal and is replaced by an exact multiset conservation proof
> (per-head identity `H ∪ {x} = H' ∪ {c}`, telescoped). The corrected claim reads
> `Sort_9(H(N) ∪ T(N+1)) = Sort_9(SENTINEL^9 ∪ {x(0..N−1)})` — see items 1–2 in the header.

**Computational verification**: exact Python model of the recurrence & the split schedule
over 300 streams × p=2..7 = **1,800 checks (random + duplicate-heavy + 0/2³⁰ extremes),
0 mismatches** vs `sorted(seq)[8]` (the exact k-th of the frozen golden model). This is
REFERENCES evidence only — **RTL bit-exactness is NOT yet verified** (§0 deliverables).

### 1.3 Semantic answer to the specific question
**Yes, head and tail can temporarily represent different input prefixes without affecting the
final combined sorted list**, PROVIDED (i) the final registered carry is drained into the tail
before `L[8]` is consumed, and (ii) `floor_new`/`thr`/FSM are gated on the drained valid signal,
never on the in-flight `H∪T`. The previous 10B.12R "stale-L dependency" objection is refuted;
the real correctness condition is **drain-before-decision**.

## 2. Exact cycle and throughput ledger (p = 2..7)

Stage 1 depth = `p` compare-select cells (each 31-bit `<` + 2:1 mux); Stage 2 depth =
`9−p` compare-select cells. Both are combinational within one cycle, on disjoint state:
**critical path ≈ max(p, 9−p) + 1 cells**, minimized at p=4 or 5 (~5 cells) vs baseline 9
cells — the LTP reduction is REAL (≈ 5/9 of the insertion cascade, estimate: generic ltp
170 → ~100–120 levels; NOT measured).

| p | Stage1 depth | Stage2 depth | min II | elems/cycle | cycles for 128 (incl. drain) | earliest valid `L[8]` | extra data FFs |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 2 | 7 | **1** | 1 | **129** | cycle 128 (drain) | 31 |
| 3 | 3 | 6 | **1** | 1 | **129** | cycle 128 | 31 |
| 4 | 4 | 5 | **1** | 1 | **129** | cycle 128 | 31 |
| 5 | 5 | 4 | **1** | 1 | **129** | cycle 128 | 31 |
| 6 | 6 | 3 | **1** | 1 | **129** | cycle 128 | 31 |
| 7 | 7 | 2 | **1** | 1 | **129** | cycle 128 | 31 |

Control state required: `c_reg[30:0]` (31 FF), `c_v` (1 FF); a `drain` phase flag (1 FF) and
the existing `sc`/`burst_total`/`running`; per-frame reset of `H`/`T` to sentinel (no new ring
pointer needed). Decision `floor_new` must select `Sort_9(H ∪ T_next_drain)[8]` on the drain
cycle — **this union requires a small final 9-value merge** (top-9 of 9 values = sort 9, ~30
compare-select cells, one extra cycle of latency if implemented as a separate cycle; total
130 cycles including final merge). Note precisely: at the drain cycle `H` has p entries and
`T` has 9−p entries, so `H∪T` has exactly 9 entries; extracting `L[8]` = 9-element maximum
of this 9-element multiset ≈ `8` compare levels (NOT full sort). Latency: 1 extra drain cycle
relative to baseline (129–130 vs 128 cycles/frame), both below the 256/500 budgets below.

> **[CORRECTED in 12R.2 §3 — kept verbatim for history.]** The top-of-9 extraction is NOT an
> 8-level maximum tree over 9 values. Because `H` and `T` are each internally sorted, the
> exact k-th is `floor_new = max(H[p−1], T(N+1)[8−p])` — **one 31-bit comparator + one 2:1
> mux** (~150–200 gates, not ~250–400). Two schedules (A: final max in drain cycle, 129 cycles;
> B: separate decision cycle, 130 cycles) with exact edge tables are in 12R.2 §3–§4.

### 2.1 Two timing models — kept strictly separate

| timing model | frame interval | 128 (+2 drain) cycles | margin | append/load overlap? | `overflow_sticky` |
|---|---:|---:|---|---|---|
| (1) conservative 1 sample/clk (`sample_valid=1` every clock, `FRAME_LEN=256`) | **256 clock cycles** | 129–130 | **~1.97×** | load at cycle 256 ≫ drain at 129–130 → no overlap | **stays 0** (can assert `load && running` AND `load && c_v_drain` never fire) |
| (2) real 16 kHz sampling on 125 ns implementation clock | 62,500 ns/sample = **500 implementation-clock cycles/sample**; frame = 128,000 cycles | 129–130 | **~985×** | enormous separation | **stays 0** |

Conclusion: under BOTH models, II=1, one element/cycle, 129–130 cycles/frame, append does not
overlap the burst, no in-flight update is lost or overwritten, and same-frame causality holds
provided `floor`/`thr`/FSM step on the drained k-th (frame t's decision uses E_0..E_t). The
additional 1–2 cycles are intra-frame latency only (frame_valid shifts by 1–2 clocks), which
is a harness alignment change, not a semantic change — but must be re-verified (§0).

## 3. Corrected area estimate (no full-table duplication)

The state-partitioned pipeline does NOT duplicate `L`: it splits the existing 279 `L` FFs into
`H` (p×31) + `T` ((9−p)×31), plus ONE extra 31-bit carry register and control bits:

| item | width | extra FFs vs baseline |
|---|---:|---:|
| `carry[p]` register `c_reg` | 31 | **+31** |
| carry valid `c_v` | 1 | +1 |
| drain / phase flag | 1 | +1 (or reuse `running`/`sc`) |
| `H`/`T` split | p×31 + (9−p)×31 = 9×31 | **0** (same 279 bits) |
| final top-of-9 extraction | combinational (~8 cmp levels, ~9×31 mux) | 0 FFs |
| **TOTAL extra data+control FFs** | — | **≈ +33 FFs** |

Using the MEASURED 125 ns sequential coefficient **21.27 µm²/FF** (95,823.2 µm² / 4,505
`dfxtp_2`), +33 FFs ≈ **+702 µm²** sequential area (ESTIMATE), versus 10B.12R's naive
+279/+558 data FFs ≈ +5.9k/+11.9k µm². The naive estimate was **8.5×–17× too large**.
Additional combinational cost: the final top-of-9 network (~8×31 compare-select ≈ ~250–400
generic gates, ESTIMATE); meanwhile each of the two per-cycle insertion networks is shallower
(`max(p,9−p)` vs 9 stages) but total insertion compare count is roughly unchanged
(p + (9−p) = 9 stages/cycle), so combinational area is approximately flat (+final top-of-9).

**Repair-buffer reduction: UNPROVEN.** The 100 ns (7,506 buffers) vs 125 ns (7,511 buffers)
comparison shows effectively zero sensitivity to +17.8 ns setup slack; we DO NOT claim any
repair-buffer saving until the candidate is synthesized and routed. Net routed area ESTIMATE:
**+0.7k to +2k µm²** (dominated by +33 FFs + small final top-of-9 network, ± placement ripple),
i.e. approximately area-neutral, NOT the +7.5–12.7k µm² claimed in 10B.12R.

## 4. Corrected B3 comparator count (bitonic-128)

10B.12R stated "bitonic 128 = ~4,480 comparators" — **UNSUPPORTED and WRONG**. Exact
construction for `N = 2⁷ = 128`: stage k (`k=1..7`) has k sub-stages, each with N/2 = 64
comparators ⇒ `Σ_{k=1..7} k·64 = 64·28 =` **1,792 comparators** for the full 128-input
bitonic sorting network (formula `n(n+1)/2 · N/2 = 28·64 = 1,792`). Information-theoretic
lower bound for selecting the 9th of 128: `log₂ C(128,9) ≈ 44.1` comparisons (so any exact
selection network needs ≥45 comparators; bitonic's 1,792 is far above). A **pruned** network
that only yields the smallest 9 values can remove comparators in later stages of the descending
half, but no pruned implementation exists in this repo — any pruned count is an **UNMEASURED
ESTIMATE**; do not quote a number without synthesizing it. Relative to the baseline insertion
network (~9×31 compare-select stages/cycle ≈ 9 comparators/cycle, 128 cycles), full bitonic
1,792 comparators in one cycle is still ~199× more comparators → area impact remains strongly
negative even after the correction, so B3's area verdict (reject) is unchanged, with the correct
count 1,792 (not 4,480).

## 5. E2 wording (possible future direction, NOT approved)

E2 (compiled custom 128×31 single-port SRAM replacing the 3,968-FF ring) stays a **possible
future research direction only** — no OpenRAM run, no RTL change. MEASURED stock macro LEFs in
this PDK are 190.7k–284.5k µm² (too large); E2's ~20–40k µm² is an **unverified estimate**
for a generated macro. Missing evidence before ANY net-area claim:
1. Actual generated 128×31 macro dimensions (LEF SIZE / GDS extent) from a real compilation.
2. Liberty (timing/names), LEF (physical/pins), and GDS views available and PDK-consistent.
3. Read latency and sustained one-word-per-cycle behavior over 128 consecutive reads
   (the rescan burst reads 1 word/cycle; a multi-cycle read breaks II=1 or needs buffering).
4. Write/read scheduling and read-after-write behavior (append at cycle 0, burst reads from
   oldest; must provide the just-appended value in the same frame without stale reads).
5. Macro peripheral / well-tap / power-grid / level-shifter and placement-halo overhead.
6. Removal of the existing ring read mux (`win[scan]`) and write logic, and net cell-area delta.
7. **Total placed area including macro area** (not only stdcell area — the core/floorplan must
   grow if the macro is larger than the FF array it replaces).
8. Full-corner timing and physical verification compatibility (DRC/LVS/XOR/antenna with the
   macro's LEF/GDS, LVS Netgen deck, 9 corners).

## 6. Revised conclusion — C status, precisely qualified

| claim | status |
|---|---|
| `carry[p]` independent of `L[p..8]`; state-partitioned II=1 feasible | **PROVEN** from RTL recurrence (§1) |
| Cycle ledger 129–130 cycles/frame ≤ 256 (conservative) and ≤ 500 (16 kHz @125ns); `overflow_sticky=0` | **PROVEN analytically** under both timing models (§2) |
| Exact post-append k-th via head/tail prefix invariant + final carry drain | **PROVEN on reference model** (1,800-check stress, §1.2); **NOT YET VERIFIED IN RTL** |
| Additional state ≈ +33 FFs ≈ +0.7k µm² (vs naive +279/+558 FFs) | **ESTIMATE**, not measured |
| Routed area benefit / repair-buffer change | **NOT MEASURED** — repair reduction explicitly UNPROVEN |
| Approve C for implementation | **NO.** The abstract schedule is valid, but bit-exact RTL, throughput forensics, generic ltp, and routed 125 ns PPA (net area must genuinely drop per §5 of 10B.12R) are all unverified. |

**Recommended next candidate**: C with cut p=4 or p=5 (balanced stage depths 4/5 or 5/4,
+33 FFs) is the only candidate whose corrected feasibility justifies an RTL *experiment* —
but only if the user approves a new Phase 10B.12.1 implementation + verification task. E2
remains a separate, unapproved long-term macro study.

### Verification gates if C is ever approved for RTL
1. Candidate in independent file (`rtl/candidates/r2_tracker_pipeline.sv`) + standalone cocotb;
   frozen `rtl/r2_vad.sv` and `model/r2_bitexact.py` untouched.
2. 919 dev recordings frame-level AND top-level continuous-sample differential, 0 diffs on
   floor/thr/state/counters/pulses — with the 1–2 cycle drain alignment handled explicitly.
3. Legal-input extreme `E=2³⁰` (10B.12R §4 counterexample) and multiset/duplicate/eviction/
   warm-up vectors (golden tests 2a/2b/3a–3g).
4. Throughput forensics: `overflow_sticky=0`, `max_busy_cycles ≤ 129–130`, no drain-overlap
   sticky, cycle ledger asserted on continuous worst-case input.
   > **[CORRECTED in 12R.2 §5]** `max_busy_cycles` records `cnt_new` at the load edge
   > (`rtl/r2_vad.sv:205–212`) — the PLANNED burst length, not measured busy cycles; the gate
   > must use a separate TB counter over `running || draining || deciding` (≤130 A / ≤131 B).
5. Formal P1–P8 re-instantiation on the updated done/drain timing.
6. Generic synth ltp/cells/FFs vs baseline (13,529 cells / 4,509 FF / tracker ltp 170).
7. SKY130A routed at 125 ns with the SAME config: sequential/comb/repair/stdcell/total placed
   area and all 9 corners; **net routed area must DECREASE** (10B.12R §5 objective), otherwise
   reject despite any timing win.
8. heldout-v2 stays SEALED.

## 7. Evidence ledger
- `rtl/r2_vad.sv:182–193, 228–252` — exact insertion recurrence & registered update.
- `model/r2_bitexact.py` — golden k-th oracle used in the 1,800-check stress.
- `analysis/asic/phase-10b.11/r2_125ns.json` — MEASURED 21.27 µm²/FF, 4,505 seq, 7,511 repair.
- `docs/phase-10b.12r-architecture-audit.md` — original audit (withdrawn C claims preserved).
- PDK `sky130_sram_macros/lef` — stock macro sizes (MEASURED).
