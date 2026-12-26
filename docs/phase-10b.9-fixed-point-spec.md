# Phase 10B.9 — R2 Fixed-Point Specification (derived widths, normative)

Every width below is DERIVED from ranges (no guessed bit widths); the reference model
`model/r2_bitexact.py` enforces each with explicit masks + overflow exceptions so the RTL and the
golden model disagree loudly on any width violation. Constants come from the 10B.8 registry
(cfg SHA `fa9d6610…`): `onset_t_abs=1_000_000`, `sus_t_abs=250_000`, `sus_t_max=16_000_000`,
k_on=4.0 (k_on_q8=1024), k_sus=2.0 (k_sus_q8=512), W=128, k index 8, OF=3, H=16, RC=8, R=0,
FRAME_LEN=256, shift=8.

## 1. Signal width table

| signal | bits | signed | range | derivation |
|---|---:|---|---|---|
| pcm_sample | 16 | signed | −32768..32767 | input contract (§0 algorithm spec) |
| square x² | 31 | unsigned | 0..2^30 | \|x\|≤2^15 → x² ≤ 2^30; 32-bit product bit 31 constant 0 (baseline rule reused) |
| acc | 39 | unsigned | 0..2^38 | 256 × 2^30 = 2^38 max |
| energy E | 31 | unsigned | 0..2^30 | acc >> 8 (exact, non-negative → truncation == floor == RTL >>>) |
| window slot | 31 | unsigned | same as E | stores E verbatim |
| floor F | 31 | unsigned | 0..2^30 | F = kth(E) ∈ window ⊂ E range; init 1_000_000 |
| thr_on_raw | 33 | unsigned | 0..2^32 | F << 2 ≤ 2^30·4 = 2^32 |
| thr_on | 33 | unsigned | 1_000_000..2^32 | max(thr_on_raw, 1e6) |
| thr_quiet_raw | 32 | unsigned | 0..2^31 | F << 1 ≤ 2^31 |
| thr_quiet | 24 | unsigned | 250_000..16_000_000 | clamp; 16e6 < 2^24 = 16,777,216 ✓ |
| c_on | 2 | unsigned | 0..2 | counts 0→2 then state leaves (transition consumes value 3) |
| hang_cnt | 5 | unsigned | 0..16 | load 16, decrement; 0 only as transition condition (never held) |
| c_rel | 4 | unsigned | 0..8 | load 8 as above |
| refr | 0 (tied) | — | R=0 | remove in RTL unless R exposed |
| frame_index | 32 | unsigned | diagnostic wrap | not an output contract |
| state | 3 | unsigned | 0..4 | 3 illegal encodings → next-state default LISTENING |

## 2. Operation ledger (operand bits → result bits, truncation, rounding, overflow)

| # | operation | operands | exact result | stored bits | truncation | rounding | overflow behaviour |
|---|---|---|---|---:|---|---|
| O1 | square | 16s × 16s | 32u (bit31=0) | 31 | drop bit31 (constant 0) | n/a | impossible (≤2^30) |
| O2 | accumulate | 39u + 31u | ≤ 2^38+2^39−1? no: max final = 2^38 | 39 | none | exact | impossible; saturate guard optional (tie: never fires) |
| O3 | >>8 | 39u | ≤2^30 | 31 | low 8 bits discarded | floor (== RTL >>>) | impossible |
| O4 | kth select | 128×31u | one of inputs | 31 | none | exact | n/a (value in E range) |
| O5 | F<<2 | 31u | ≤2^32 | 33 | none | exact | width-checked mask |
| O6 | max(·,1e6) | 33u, 20u(const) | 33u | 33 | — | — | — |
| O7 | F<<1 | 31u | ≤2^31 | 32 | none | exact | mask |
| O8 | clamp[250k,16M] | 32u | 24u | 24 | — | — | — |
| O9 | compare E≥thr_on | zero-extend E to 33 | 1b | 1 | — | — | — |
| O10 | compare E<thr_quiet | zero-extend E to 32 (or thr_quiet to 31) | 1b | 1 | — | — | — |
| O11 | counters ±1, load | per table | same | per table | wrap impossible by guard (decrement only when >0 / in-state) | — | saturating semantics proven by tests 12a–1f |

There are NO multiplications by runtime operands, NO divisions, NO rounding anywhere: both
threshold multiples are powers of two for this candidate (4.0 and 2.0) → pure shifts. This is a
deliberate, registry-verified property of `fa9d6610…`; the fixed shift encodings `k_on_shift=2`,
`k_sus_shift=1` are part of the spec constants. A future non-power k would add one constant
multiplier and a new width row here — not allowed silently.

## 3. Comparison semantics (exact, normative)

- onset: `E >= thr_on` (ge, unsigned, 33-bit common width after extension).
- quiet: `E < thr_quiet` (lt, 32-bit common width).
- threshold freshness: both computed AFTER frame t's window insert + possible evict + kth (same
  frame, algorithm spec §7). RTL pipelining may precompute from window(t−1) ONLY if a new spec
  version + re-run equivalence accepts the delta; current spec forbids it.

## 4. Reset / initial values

state=LISTENING; window count=0 (empty); F=1_000_000; thr_on=4_000_000; thr_quiet=2_000_000
(both from §2 O5–O8 on the init F — note thr_quiet here is ABOVE sus_t_abs because init F is
1e6, tests 1c/1d pin these four numbers); c_on=hang=c_rel=0; refr=0; frame_index=0; outputs
active/start/end = 0.

## 5. Range sanity vs corpus (informative, from v3-dev measured energies)

speech p05 513 / p50 1.1M / p95 18M; noise p50 4.1M; music p50 24.2M — all within the 31-bit
range; thr_quiet clamp ceiling 16M sits near speech p95 (design point of 10B.8); no saturation
events across 919 recordings in the golden model (asserted via masks in tests).
