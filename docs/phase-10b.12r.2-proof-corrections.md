# Phase 10B.12R.2 — Pipeline Proof and Cycle-Ledger Corrections (research only)

Status: **COMPLETE — corrections to Phase 10B.12R.1 §1–§4, §6.** No RTL modified
(`rtl/r2_vad.sv` SHA `260983b1…` pre/post), no frozen model change, no synthesis/LibreLane run,
no heldout access (`25e6dd39…`), no E2/OpenRAM work. Baseline `ce1a4e2` = origin (0/0).
This document supersedes the informal domination proof, the drain off-by-one, the
"8-level top-of-9" extraction and the `max_busy_cycles` wording in 12R.1; 12R.1 is annotated
(inline notices + header) rather than silently rewritten.

## 0. Corrections applied (delta from 12R.1)

| # | 12R.1 text | corrected here |
|---|---|---|
| 1 | Theorem proof by "dominating sub-multiset" prose | exact multiset conservation (§1) |
| 2 | "`T(N) = Sort_{9−p}({c(0)..c(N−1)})`", "`Sort_9(H(N) ∪ T(N))`" | `T(N+1)` after the drain cycle (§2) |
| 3 | "top-of-9 = ~8 compare levels, 9×31 mux" | `floor = max(H[p−1], T[8−p])` — 1 comparator + 1 mux (§3) |
| 4 | 129–130 cycle ledger without exact edges | explicit edge table, schedules A/B (§4) |
| 5 | "`max_busy_cycles` peak burst length observed" | it records `cnt_new` at load = PLANNED length, not measured running cycles (§5) |
| 6 | "final top-of-9 network ~250–400 gates" | 1 comparator + 31-bit 2:1 mux ≈ 150–200 gates (estimate) (§6) |
| — | bitonic-128 = 1,792 (from 12R.1) | confirmed unchanged; no pruned-top-9 count invented (§6) |

## 1. Exact multiset conservation (replaces the domination argument)

### 1.1 Single head insertion
Let `H = [h_0 ≤ … ≤ h_{p−1}]` be the ascending p-entry head, `x` an input element. The head stage
computes (exactly `rtl/r2_vad.sv:182–193` restricted to indices `0..p−1`):
`carry_0 = x`; for `i = 0..p−1`:
`if (carry_i < h_i) { h'_i = carry_i; carry_{i+1} = h_i } else { h'_i = h_i; carry_{i+1} = carry_i }`.

**Lemma 1 (stage identity, multisets incl. duplicates & sentinels).** For every i,
`{carry_i, h_i} = {h'_i, carry_{i+1}}` as multisets. (Case `carry_i < h_i`: both sides =
`{carry_i, h_i}`. Case `carry_i ≥ h_i`: both sides = `{h_i, carry_i}`; equality ties go to the
second branch and leave the pair unchanged. Sentinels are ordinary values in this statement.)

**Theorem 1 (head conservation).** Taking the multiset union over i = 0..p−1 and cancelling the
interior carries `carry_1..carry_{p−1}` (which appear once on each side):
`H ∪ {x} = H' ∪ {c}` with `c := carry_p`. ⋄

### 1.2 Telescoping over the window
Apply Theorem 1 per input cycle t = 0..N−1 with `x = x(t)`, `H = H(t)`, `H' = H(t+1)`,
`c = c(t)`:
`H(t) ∪ {x(t)} = H(t+1) ∪ {c(t)}`.
Chaining over t and cancelling `H(1)..H(N−1)`:
```
H(0) ∪ {x(0), …, x(N−1)}  =  H(N) ∪ {c(0), …, c(N−1)}          (multiset equality)   (★)
```
With `H(0) = SENTINEL^p`: `SENTINEL^p ⊎ {x(0..N−1)} = H(N) ⊎ {c(0..N−1)}`.

### 1.3 Properties derived from (★)
(a) **H(N) is the p smallest real inputs (sentinel-padded).** Each head stage is exactly
"insert x, drop the maximum": from Lemma 1, `max(H') ≤ c` (for all i, `h'_i = min(carry_i, h_i)
≤ carry_i ≤ carry_p = c`), and `H' ∪ {c} = H ∪ {x}`. By induction from `H(0)=SENTINEL^p`:
`H(N) = Sort_p({x(0..N−1)} ∪ SENTINEL^p)` as an ascending multiset. If N ≥ p, H(N) has no
sentinel; if N < p it is padded with sentinels *as ordinary multiset elements*.

(b) **Every carry ≥ max(H(N)) — for a completed window with ≥ 9 real values.**
`c(t) = max(x(t), H(t)[0..p−1])` is the (p+1)-st smallest of `{x(0..t)} ∪ SENTINEL^p`
(Lemma 2 of 12R.1 / direct from the recurrence). Order statistics are monotone under multiset
inclusion: the (p+1)-st smallest of a prefix ≥ the (p+1)-st smallest of the full window.
And the (p+1)-st smallest of the full window ≥ the p-th smallest = `max(H(N))` (distinct or
equal — multiset). Hence `∀t: c(t) ≥ max(H(N))`, and trivially `SENTINEL ≥ max(H(N))`.

(c) **Exact 9-smallest composition.** From (★), `SENTINEL^9 ∪ {x(0..N−1)} = H(N) ⊎
({c(0..N−1)} ∪ SENTINEL^{9−p})`. By (b), every element of `{c} ∪ SENTINEL^{9−p}` is ≥ every
element of `H(N)`, so the multiset of the 9 smallest elements splits:
```
Sort_9(SENTINEL^9 ∪ {x(0..N−1)})  =  H(N) ∪ Sort_{9−p}({c(0..N−1)} ∪ SENTINEL^{9−p})    (★★)
```
which is `H(N) ∪ T_final` once the tail holds the smallest `9−p` carries (§2).

(d) **Duplicates:** every step is multiset equality with multiplicity (Lemma 1 handles equal
values in either branch; `Sort_k` counts duplicates). (e) **Legal maximum E=2^30:** all legal
energies are ≤ 2^30 < SENTINEL = 2^31−1, so sentinels never displace a real value and never
appear among the 9 smallest when N ≥ 9; for N ≤ 8 the warm-up guard `cnt > 8` keeps
`FLOOR_INIT` (unchanged from the frozen RTL). (f) **Numerical check:** multiset identity
verified on 2,000 random head-insertions (incl. sentinels/duplicates) and telescoping (★) on
200 random streams — 0 failures (Python reference, not RTL).

## 2. Drain-cycle off-by-one fix (explicit cycle numbering)

Define cycle t = the clock cycle **before** edge t (state `H(t), T(t), c_reg(t), c_v(t)` exists
at the beginning of cycle t). Initial: `H(0)=SENTINEL^p`, `T(0)=SENTINEL^{9−p}`, `c_v(0)=0`.

- Cycle t (0 ≤ t ≤ N−1): Stage 1 reads `x(t)` with `H(t)` → at the edge `t→t+1`:
  `H(t+1) ← H_next`, `c_reg(t+1) ← c(t)`, `c_v(t+1) ← 1`.
- Cycle t (t ≥ 1): Stage 2 consumes `c_reg(t) = c(t−1)` with `T(t)` → at edge `t→t+1`:
  `T(t+1) ← Sort_{9−p}(T(t) ∪ {c(t−1)})`.
- Drain cycle N: Stage 2 consumes `c_reg(N) = c(N−1)` with `T(N)` → at edge `N→N+1`:
  `T(N+1) ← Sort_{9−p}(T(N) ∪ {c(N−1)}) = Sort_{9−p}({c(0..N−1)} ∪ SENTINEL^{9−p})`.

**Invariant (corrected):** for all `t ≥ 1`,
```
T(t) = Sort_{9−p}({c(0), …, c(t−2)} ∪ SENTINEL^{9−p})
```
Proof: base t=1: `c_v(0)=0` so no insertion yet, `T(1)=SENTINEL^{9−p}`; step t→t+1 inserts
`c(t−1)` → the set extends to `{c(0)..c(t−1)}`. ∎

At the beginning of cycle N (after the last input edge): `H(N)` holds all N inputs (Theorem 1
(a)), `T(N) = Sort_{9−p}({c(0..N−2)} ∪ SENTINEL^{9−p})`, `c_reg(N)=c(N−1)` valid.
**After the drain edge** (beginning of cycle N+1) the completed tail is
`T(N+1) = Sort_{9−p}({c(0..N−1)} ∪ SENTINEL^{9−p})`.
So (★★) reads: `Sort_9(SENTINEL^9 ∪ {x}) = H(N) ∪ T(N+1)` — **not** `T(N)`.
Numerically confirmed: pre-drain `max(H(N)[p−1], T(N)[8−p])` gives a wrong value on the sampled
stream while the post-drain form is exact (p=2,4,7 tested).

All later references in this document use `T(N+1)` for the completed tail.

## 3. Corrected final k-th extraction (`floor`)

`H(N)` is ascending with p entries ⇒ its maximum is `H(N)[p−1]`. `T(N+1)` is ascending with
`9−p` entries ⇒ its maximum is `T(N+1)[8−p]`. The union has exactly 9 entries, and its
maximum (= the 9th smallest, 0-based index 8) is the max of the two maxima:

```
floor_new = max(H(N)[p−1], T(N+1)[8−p])
```

Cost: **one 31-bit unsigned comparator + one 31-bit 2:1 mux** (ESTIMATE ≈ 70–80 + ~93 ≈
150–200 generic gates). The 12R.1 "~8-level maximum tree / 9-element sort" was wrong —
corrected here. Numerically verified exact on sampled streams for p=2,4,7.

### Two valid schedules (both estimates until RTL exists; neither timed)

**Schedule A — final max in the drain cycle.** During drain cycle N, Stage 2 computes
`T_next = Sort_{9−p}(T(N) ∪ {c(N−1)})` combinationally and `floor_new = max(H(N)[p−1],
T_next[8−p])` in the SAME cycle. Critical path of the drain cycle:
`(9−p) compare-select stages (Stage 2)  +  1 comparator + 1 mux`.
Cycle count: N input + 1 drain = **129 cycles** (N=128). Worst-cycle depth for p=2..7:
`max(p, 9−p+1)` → p=2:7, p=3:6, p=4:5, p=5:5, p=6:6, p=7:7 — best p=4 or 5
(`Stage1=4/5`, `Stage2+final=6/5`). Depth vs baseline 9 stages: ≈ 5/9 (estimate only).

**Schedule B — drain then separate decision cycle.** Cycle N drains (Stage 2 only, depth `9−p`);
cycle N+1 computes `floor_new = max(H(N)[p−1], T(N+1)[8−p])` (1 comparator + mux, depth ≈1).
Cycle count: N + drain + decision = **130 cycles**. Worst-cycle depth `max(p, 9−p)` → p=4/5: 5.

No timing claim is made for either schedule: they are architecture estimates pending RTL +
synthesis. Schedule A is one cycle shorter but puts the comparator after Stage 2's path;
schedule B balances every cycle to `max(p, 9−p)` at the cost of one extra cycle.

## 4. Corrected cycle ledger and top-level semantics (exact clock edges)

Let **E0** be the rising edge that latches `load` (= `energy_complete`). Burst input cycles are
the N cycles after E0 (Stage 1 consumes `x(t) = win[scan]`, t=0..N−1).

| event | Schedule A | Schedule B |
|---|---|---|
| load edge `E0` (`load=1`, energy_complete) | H←SENTINEL^p, T←SENTINEL^{9−p}, c_v←0, scan←oldest | same |
| input cycles (Stage 1 on x(t)) | cycles 1..N after E0 | same |
| Stage 2 cycles (c(t−1), t=1..N−1) | cycles 2..N | same |
| drain cycle (Stage 2 on c(N−1)) | cycle N+1 | cycle N+1 |
| `floor_new` valid (comb) | cycle N+1 (drain cycle) | cycle N+2 (decision cycle) |
| `floor` register update edge | edge (N+1)→(N+2) | edge (N+2)→(N+3) |
| FSM `step` (= `decide`) | cycle N+1 | cycle N+2 |
| FSM state / pulses / `thr_on` / `thr_quiet` / `frame_energy` latch | edge (N+1)→(N+2) | edge (N+2)→(N+3) |
| `done` (registered) and `frame_valid` | cycle N+2 | cycle N+3 |
| `energy_latched` consumption (FSM step) | cycle N+1 | cycle N+2 |

Guard `cnt > 8` for `floor` update unchanged: for N ≤ 8 `floor_new = floor` (FLOOR_INIT or held).

**Same-frame causality**: the decision uses `energy_latched = E(t)` (latched at E0, unchanged
until the NEXT `energy_complete`, which is ≥ 256 cycles later) and `floor_new` derived from the
post-append window `x(0..N−1)` including `E(t)`. ✓

**No overlap of next load**: in the conservative continuous-input model (1 sample every clock,
`FRAME_LEN=256`), the next `energy_complete` occurs **256 cycles** after E0. Drain/decision end
at cycle N+1 or N+2 ≤ 130 ⇒ next load is ≥ 126 cycles later than the decision: `load` cannot
overlap burst, drain or decision. In the 16 kHz @125 ns model, one sample = 62,500 ns = 500
implementation-clock cycles, one frame = 128,000 cycles: margin is ~985×. The two timing models
stay separate (as required in 12R.1 §2.1).

**Total cycles**: N=128 → **129 (A) / 130 (B)** after E0 for the decision; the baseline frozen
RTL decides on its 128th running cycle (cycle N) and registers `done`/`frame_valid` one cycle
later. Net latency increase = +1 cycle (A) or +2 cycles (B) — a harness phase-alignment change,
not a semantic change.

## 5. Throughput telemetry — corrected requirement

Inspected `rtl/r2_vad.sv:205–212`:
```
if (load && running) overflow_q <= 1'b1;
if (load && (cnt_new > max_busy)) max_busy <= cnt_new;
```
- `max_busy_cycles` records **`cnt_new` at the load edge** — the *planned* burst length
  (= min(cnt+1, W)), **not** the actual number of cycles `running` was high. The comment
  "peak burst length observed since reset" is inaccurate; 12R.1's wording "actual busy cycles"
  must not be used for this signal.
- `overflow_sticky` in the frozen RTL covers only `load && running`; it does not watch the
  future drain/decision phases.

**Requirement for a candidate (verification-side, no change to frozen RTL now):**
1. A TB (or candidate-only) counter `busy_cyc` incrementing every cycle where
   `running || draining || deciding`, recording max over the run; assert
   `max(busy_cyc) ≤ 130` (schedule A) or `≤ 131` (schedule B) on continuous worst-case input.
2. An extended sticky fault bit `overlap_fault` covering
   `load && (running || draining || deciding)` — must stay 0 across all driven streams and the
   919-recording sweep.
3. Keep the existing `max_busy_cycles` meaning documented as "planned burst length at load"
   (or rename in the candidate); do not claim it measured real busy duration.
4. Cycle-accurate ledger assertion in the harness: count cycles from `energy_complete` to
   `frame_valid` per frame and check = N+2 (A) / N+3 (B) (registered-done convention).

## 6. Area and B3

| item | value | status |
|---|---:|---|
| additional state bits | `c_reg[30:0]` 31 + `c_v` 1 + drain/phase 1 = **+33 FF** | ESTIMATE |
| mapped sequential area | 33 × 21.27 µm²/FF = **≈ +702 µm²** | ESTIMATE (21.27 measured from 125 ns run) |
| final extraction comb | **1 × 31-bit comparator + 1 × 31-bit 2:1 mux ≈ 150–200 gates** | ESTIMATE |
| insertion network | two stages `p` and `9−p` compare-select (total 9 stages/cycle, same as baseline; shallower per-cycle depth `max(p,9−p)` or +1) | ESTIMATE |
| repair-buffer change | **UNMEASURED / UNPROVEN** — do not infer from 100 vs 125 ns runs | — |
| routed total area | **UNMEASURED** — must be measured after RTL + 125 ns flow; must genuinely decrease or candidate is rejected | — |

Corrected full bitonic-128 sorting network = **1,792 comparators** (`Σ k·64 = 28·64`,
confirmed in 12R.1); **no pruned top-9 count is inferred** here (would require an actual
network synthesis — not done). B's area rejection stands.

## 7. Status summary and next gate

| claim | status |
|---|---|
| exact multiset conservation → `H(N) ∪ T(N+1) = Sort_9(SENTINEL^9 ∪ x)` | **PROVEN** (§1–§2) + numerically checked |
| `floor_new = max(H[p−1], T(N+1)[8−p])` | **PROVEN** + numerically checked |
| cycle ledger: 129 (A) / 130 (B) cycles ≤ 256; no load overlap; same-frame causality | **PROVEN analytically** (§4) |
| throughput telemetry requirement (busy counter + extended sticky) | **SPECIFIED** (§5; not implemented) |
| bit-exact in RTL on 919 recordings | **NOT VERIFIED** |
| routed area benefit at 125 ns | **NOT MEASURED** |
| approve C for implementation? | **NO** — the above is research evidence only; awaits user decision on a separate 10B.12.1 task |

No RTL/model/heldout/synthesis actions in this phase.

## 8. Evidence ledger
- `rtl/r2_vad.sv:182–193, 205–212, 228–252` (recurrence, telemetry, registered update).
- `model/r2_bitexact.py` — golden `sorted(win)[8]` oracle for the numerical checks.
- `analysis/asic/phase-10b.11/r2_125ns.json` — 21.27 µm²/FF, 4,505 seq, 7,511 repair.
- `docs/phase-10b.12r.1-pipeline-correction.md` — previous version (corrected in place with notices).
- `docs/phase-10b.12r-architecture-audit.md` — original 12R audit (partially superseded).
