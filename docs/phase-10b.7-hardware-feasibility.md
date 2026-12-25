# Phase 10B.7 — Hardware Feasibility of Candidate Mechanisms (analysis only; no RTL touched)

Scope: per spec §8, cost/structure analysis of the RESEARCH candidate (`cand10b7_models.py`,
integer streaming) vs the frozen baseline (`rtl/pcm_vad.sv`, 2148 cells @Yosys 0.52, 87 FFs).
No RTL implemented this phase; numbers below are structural estimates (register/ops counts), NOT
synthesis results — synthesis claims require the RTL itself (future phase).

## 1. Baseline reference (frozen, measured)

1 energy datapath: 39-bit acc + 16-bit idx; FSM: 1-bit state + 2/3-bit counters + compares on
31-bit E. 87 FFs, 2148 generic cells; frame cadence = 1 sample/cycle, decision once per 256
samples. Critical path (10B): squarer→acc→compare→FSM ~73-stage net chains at 20 ns target.

## 2. Per-mechanism incremental cost (candidate FSM, integer formulation as implemented)

| mechanism | extra state | extra arithmetic | per-frame cost | latency added | risks |
|---|---|---|---|---|---|
| M1 adaptive floor (Q8, 31+8-bit) | ~39 FF (floor_q8) + mode mux | 2× signed shift-add (diff>>shift, shift state-mux), 2 clamps | 2 shifts + 3 adds | none (same grid) | Q8 overflow bounded by clamps (test 9); floor init/clamp constants harden; NO multiplier needed |
| M2 dual thresholds | none beyond M1 | k_on/k_sus products: floor_q8(39b) × k(11b) → 50-bit, then >>16; ONE small multiplier per threshold (2 total, constant-operands ⇒ shift-add network, k on {2,4} powers-of-2 = pure shifts; fractional k costs adders) | 2 mul-shift + 2 compares | none | k must stay Q8 power-rational to avoid DSP; verify >>> vs >> in RTL (operands non-negative → equivalent, unit-tested) |
| M3 hangover/release | state 1→2 bits; hang_cnt (ceil log2 H≤64 = 6b); refr counter (≤9b) | ±1 counters + compares | trivial | +H frames release confirmation (design hangover, not onset) | dead states avoided (HANG only from ACTIVE); reset semantics |
| M4 modulation gate | exc_ema_q8 (~42b), mod_hist (K=32b shift register) | exc sub + clamp, hi compare vs 2×ema(ema>>shift), popcount-approx: replace bin().count with 5-bit running counter (+1/−1 ring) | 1 mul-shift (×2 = <<1) + popcount counter | none | popcount ring must track insert/evict bits (bit-queue + counter, 2 FF compare); threshold table tiny |
| ZCR (recorded only) | 8b frame count + prev sign | +1 compare/sample | per-SAMPLE, not per-frame | — | already exists in pcm_vad_adv datapath (reuse pattern) |

Total candidate estimate: +~130–170 FFs (floor 39, exc_ema 42, mod ring+ctr ~38, hanger/refr
~15, threshold regs reuse), NO new multipliers beyond constant-k shift-add nets if k values stay
in {2.0, 4.0} Q8 or {3.0}: 2–4 extra adders; ~30–45 % gate-area over baseline expected
(order-of-magnitude: few hundred cells), well under the advanced candidate's 3705-cell datapath.
Streaming O(1) state, no frame buffer (except 32-bit mod ring), 1 decision/frame — same cadence,
same clock domain, no division, no tables beyond constants.

## 3. RTL-implementation notes (future phase constraints)

- Parameter contract pattern (Phase 4.2) extends: k_on_q8/k_sus_q8 ≤ 4096, shifts ≥1, clamps
  ordered (sus_t_abs ≤ sus_t_max) → elaboration checks with unique CHECKFAIL tokens.
- Widths: floor_q8 max = sus_t_max<<8 ≤ 2^31<<8 → 39 bits signed-diff 40 bits; products 39×12→51
  bits; all bounded before slicing (same discipline as ENERGY_MAX checks).
- Reset: floor must init to a legal clamp value (not 0 → would make thr 0 at time 0); model does
  exactly this; RTL must mirror or bit-exactness breaks.
- Counter overflow by construction: hang_cnt/refr only decrement while >0 and load ≤ max constants.
- Formal: safety props from pcm_vad (mutual-exclusion/pulses/cadence) transfer with 4-state
  harness; add reachability props (RELEASED reachable, HANG bounded) — bounded depth like 10B.3/7.
- Verification ladder for the future RTL: lint → frozen-model differential (bit-exact energies)
  → cocotb directed (latch stream, pause stream, burst, ramp) → formal with negative control →
  synth PPA vs baseline; X-prop on reset/floor init.

## 4. Python→hardware caution (spec §8)

This phase's numbers are FLOAT-FREE in the FSM but derived from NumPy int64 energy == RTL
31-bit E (same >>8 semantics); Python >> on non-negative operands == RTL >>>. Still: no RTL exists
→ no claim of measured area/timing; the table above is design intent + structural counting only.
Synthesis numbers quoted for baseline come from the frozen repo (10B docs), not new runs.
