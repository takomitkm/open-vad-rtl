# Phase 10B.9 — R2 State Machine Specification (normative)

Reference implementation: `model/r2_bitexact.py` (class `R2Vad`); equivalence to the 10B.8 research
model proven per-frame on 919 real recordings + synthetic streams (`tests/test_r2_bitexact.py`
X1/X2). This document is the RTL source of truth for the FSM and the min-tracker hardware semantics
(spec §2).

## 1. State register

3-bit encoding: `LISTENING=0, ACTIVE=1, HANG=2, RELEASED=3, RELEASING=4`.
Illegal encodings (5..7) must return to LISTENING on the next clock (synthesis default guard).
Combinational outputs from state: `speech_active = state in {ACTIVE, HANG}`.
Pulses (registered, one frame, aligned with the frame's `frame_valid`):
`speech_start = active & ~active_q`, `speech_end = ~active & active_q`.
Consequence, normative: the END pulse coincides with the first RELEASING frame; a
RELEASED→ACTIVE re-onset and a **release-cancel→ACTIVE both emit start pulses** (cancel reopens
the audio gate without onset confirmation — intentional anti-chatter behaviour, test 11c).

## 2. Transition table (per frame t, after energy E(t) is available)

Evaluation order within a frame (NORMATIVE — see algorithm spec §3/§7):
`(a) window append → evict-if-overflow → F := kth if len>k  →  (b) thr_on/thr_quiet from new F
 →  (c) refr := refr-1 if >0  →  (d) state transition below  →  (e) output register update`

| current | condition (priority top→down) | next | counters | reason tag |
|---|---|---|---|---|
| LISTENING | refr>0 (only reachable from RELEASED w/ R>0; R2 R=0) | LISTENING | c_on:=0 | refractory |
| LISTENING | E ≥ thr_on | c_on<2: LISTENING, c_on+1 / c_on=2: **ACTIVE**, c_on:=0 | onset-pending / onset |
| LISTENING | E < thr_on | LISTENING | c_on:=0 | idle |
| RELEASED | (identical rows to LISTENING for R2, R=0) | | | |
| ACTIVE | E < thr_quiet | **HANG**, hang:=16 | hang-enter |
| ACTIVE | E ≥ thr_quiet | ACTIVE | keep |
| HANG | E ≥ thr_quiet | **ACTIVE** | hang-recover |
| HANG | E < thr_quiet ∧ hang−1 == 0 | **RELEASING** (RC>0), c_rel:=8 | release-pending |
| HANG | E < thr_quiet ∧ hang−1 == 0 ∧ RC==0 | RELEASED | release |
| HANG | E < thr_quiet ∧ hang−1 > 0 | HANG, hang:=hang−1 | hang |
| RELEASING | E ≥ thr_quiet | **ACTIVE**, c_rel:=0 | release-cancel |
| RELEASING | E < thr_quiet ∧ c_rel−1 == 0 | **RELEASED**, refr:=R(0) | release |
| RELEASING | E < thr_quiet ∧ c_rel−1 > 0 | RELEASING, c_rel−1 | release-pending |

Notes (frame-by-frame on a quiet run from ACTIVE; q#1 = first quiet frame; all pinned by tests
9a-9f and the equivalence probe):
- q#1: ACTIVE->HANG, hang_cnt recorded 16 (entry frame does not decrement).
- q#2..q#16: HANG, hang_cnt 15..1 (q#16 records 1; the value 0 is consumed by the transition and
  never held while in HANG). HANG occupies exactly 16 frames.
- q#17: HANG branch sees hang-1 == 0 -> state RELEASING with c_rel := 8 recorded; the active gate
  fell here -> **speech_end pulse on q#17**.
- q#18..q#24: RELEASING, c_rel 8..1 (decrement on each quiet frame after entry).
- q#25: c_rel-1 == 0 -> RELEASED observed. RELEASING occupies exactly 8 frames (q#17..q#24);
  full release confirmation = 25 quiet frames = 400 ms; audio-gate-off latency = hangover
  16 frames = 256 ms after the last loud frame.
- RELEASED == LISTENING for R2 (R=0). RTL MAY merge them (2 bits) if and only if the refractory
  parameter is tied off; keep it split if R is ever exposed (>0 changes the RELEASED rows).

## 3. Min-tracker hardware semantics (spec §2 — the key block)

Required FUNCTION (exact, from §2 above and algorithm spec §3): F(t) = 9th smallest (index 8) of
the multiset of the last min(W, t+1) frame energies, duplicates counted; warm-up frames 0..7 keep
the reset value 1_000_000.

### Option A — ring + rescan  ⇒ **NORMATIVE IMPLEMENTATION**
128×31-bit shift-in ring (or 7-bit pointer RAM) + 9-deep selection network (iterative-min ×9 or
144-comparator partial sort, fully pipelined: one comparison stage group per frame; 256 clk/frame
budget ⇒ 9 serial passes also trivially fit). Exact multiset semantics including eviction order
(append-then-oldest-evict). Area: ~3,968 FF (or 128×31 SRAM bits) + selection ≈ 300–600 gates.
Bit-exactness: trivial to prove by construction; chosen as the reference for RTL.

> **Phase 10B.10 correction (RTL phase; semantics unchanged, spec version stays phase-10b.9-r2).**
> "9 serial passes also trivially fit" is FALSE: 9×128 = 1152 cycles/frame > the 256-cycle budget.
> The RTL implements a SINGLE-pass scan (128 cycles, exactly the cycle budget): the post-append
> window is walked once, each value inserted into a 9-deep ascending array seeded to a sentinel >
> 2^30; `floor = L[8]`. This is the same Option-A ring and the same exact multiset k-th (a pure
> function of the window — no incremental list, which is not closed under FIFO eviction for the
> k-th statistic), proven floor/thr/state-equal to the golden model per frame on all 919 dev
> recordings. See docs/phase-10b.10-{implementation-plan,synthesis-results,verification-results}.md.

### Option B — bucketed histogram ⇒ APPROXIMATION CANDIDATE ONLY
32 coarse log2-buckets × 8-bit counts + per-bucket exact small lists. It can reproduce the
multiset k-th VALUE if (i) duplicates counted, (ii) list tie-order irrelevant (values equal),
(iii) eviction decrements the leaving value's bucket exactly, (iv) same warm-up rule. Any
deviation (e.g. reporting bucket boundary instead of exact 9th value) CHANGES ALGORITHM SEMANTICS
— the 10B.8 measurements used exact kth; adopting B requires re-running `tests/test_r2_bitexact.py`
X1/X2 to zero mismatches and a spec-version bump. Until proven equal, B may ONLY be offered as an
area-optimised alternative behind the same functional tests.

### Common normative details (both options)
- window length W=128 (2.048 s); k-th index 8; init value onset_t_abs (NOT 0);
- read-after-write SAME FRAME (frame t's decision uses E(t));
- F updates ONLY when `len > k` (frames 0..7 frozen at init);
- eviction is FIFO order (age), independent of value;
- reset clears window pointer/count, F := 1_000_000, all counters 0, state LISTENING.

## 4. Reset and warm-up acceptance (test ids)

Reset (1a–1e): LISTENING, F=1e6, thr_on=4e6, thr_quiet=2e6, no pulses.
Warm-up (2a/2b): F unchanged while len ≤ 8; first kth at frame index 8.
First-onset-latency floor = 2 frames when E ≥ 4e6 from frame 0 (5a).
Boundaries pinned: hang 15-quiet no release (9g); floor fall 8/9 frames exact (3d2); rise
119/120 frames exact (3e2); multiset duplicates (3a/3b/3c); window never > W (3g).
