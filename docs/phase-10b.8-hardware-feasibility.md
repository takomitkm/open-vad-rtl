# Phase 10B.8 — Hardware Feasibility of the Refined Candidates (analysis only, no RTL)

Object: `cand10b8_models.Vad8` (integer, streaming) — the R1/R2 shortlist configs
(`results-10b.8-mechanism-research/candidate-sha256.json`). Reference: frozen baseline
2148 cells / 87 FFs @Yosys 0.52 (repo docs). No RTL written; no bit-exact claims; structural
estimates + the concrete simplifications the SELECTED configs allow.

Selected-config constants (R1 = RISE192F1H16, R2 = M3H16RC8; both F1W128k8 + H16):
`k_on_q8=1024, k_sus_q8=512, rho_q6=192 (R1; R2: 0), rise_hist=4, onset_frames=3,
hangover_frames=16, RC8 (R2), min_window=128, min_kth=8, clamps 1M/250k/16M;
in F1 mode floor_fast/slow/active_shift are INERT (EMA params kept for F2/F3 only).`

## 1. Block inventory

| block | state | per-frame arithmetic | notes |
|---|---|---|---|
| energy datapath | 39b acc + 8b idx | reuse baseline verbatim | unchanged |
| F1 min-tracker (W=128, kth=8) | see options below | maintain **multiset k-th smallest value** (9th smallest counting duplicates — model definition `sorted(hist)[8]`) | floor = kth_value << 8 |
| thr_on / thr_quiet | — | k_on=4.0x, k_sus=2.0x are EXACT powers of two: `(floor_q8*1024)>>16 == floor_q8>>6` and `(*512)>>16 == floor_q8>>7` → **zero multipliers**, two shifters + clamp comparators | constants from candidate SHAs |
| rise gate (RH=4, OF=3) | 6×31b buffer (len = RH+OF−1) | median-of-4 = 4-cmp sort; compare `E*256 >= med*M` with **M = round(256·e^3) = 5142** (init-time constant; e³≈20.086) | 31+8 × 13-bit const multiply = shift-add tree ≈25 FA; M hardcodes from rho — recompute per config, never at runtime |
| FSM | 3b state + 2b c_on + 3b c_quiet + 5b hang + 4b c_rel + 9b refr | counters/compares | R ∈ {0,64}, RC ∈ {0,8,16} |

## 2. min-tracker implementation options (THE only real design decision)

Exact semantics (multiset, with duplicate counting, window = last 128 values):
- **(a) ring + rescan:** 128×31b FIFO; floor = 9th-smallest of ring via 9-deep partial selection
  network (9×31 comparators, pipelined 4 stages). 3,968 bits + ~250 gates. Simple, exact,
  one frame pipeline; latency irrelevant (frame = 256 sample-cycles).
- **(b) log-bucket histogram + refine:** 32 coarse buckets × 8b counts + small exact list per
  occupied bucket (~16×31b): +~550 bits, needs tie-rescan of one bucket. Area smaller, spec
  more complex; must match multiset semantics EXACTLY (k-th value, not k-th slot).
Recommendation for RTL phase: (a) first (bit-exactness easy), (b) as area optimisation.

## 3. Totals vs baseline

Registers: energy path reused + FIFO 31×128 ≈ 4k bits (≈13% of one 32 kB SRAM bit; still ~1.2k
gate-equiv) or bucket variant ~600 bits; threshold/counter/sort regs ≈ +60 FFs; counters ≈ +25 FFs.
Gates: sort/select + comparators + mux ≈ 600–1,200 GE (variant a). Expected area ≈ **1.3–1.8×
baseline** — far below the rejected 10B.7-advanced datapath (3705 cells). **No DSP, no division,
no runtime transcendentals, no frame-rate hazard** (FSM runs once per 256-cycle frame).

## 4. Fixed-point / determinism risks (close in RTL phase)

1. Warm-up: k-th defined only after >min_kth samples; model fills progressively (test 5 semantics) —
   RTL must load floor=onset_t_abs<<8 until then (reset property).
2. Ring eviction vs insert order at window-full (append-then-trim then k-th — mirror EXACTLY;
   directed cocotb case at frame 128/129 boundary).
3. k-th with duplicates: `sorted(hist)[8]` counting duplicates — histogram variant must not
   dedupe (multiset rule in spec).
4. All shifted operands non-negative → Python >> == RTL >>>; keep lint pattern; M = 5142 recomputed
   in the guard test against the model's float formula (test 4c already pins burst behaviour).
5. RELEASING→ACTIVE "release-cancel" bypasses onset confirmation BY DESIGN — waveform-documented,
   directed test; formal pulse/mutex props unchanged; new reachability props (RELEASED reachable,
   HANG bounded, floor bounded by clamps).
6. R=64 refractory hurts clean coverage (release doc §2.4) → default R=0 configs (R1/R2) carry no
   refractory block; the port stays parameterised.

## 5. Verdict

Hardware cost is small and bounded; the ONLY design item is the min-tracker representation
(§2), both variants exact-specifiable. No multiplier, no table, no division for the selected
constants. The algorithmic scope question (music-mixed onset gap) from the decision doc is
INDEPENDENT of hardware feasibility — RTL specification of R1/R2 (shared datapath, parameter
difference only: rho_q6 ∈ {0,192}, RC ∈ {0,8}) is clear to proceed once the user approves the
10B.9 scope choice.
