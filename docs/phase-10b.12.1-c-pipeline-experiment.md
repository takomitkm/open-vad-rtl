# Phase 10B.12.1 — C Pipeline RTL Candidate Experiment (research only)

Status: **EXPERIMENT COMPLETE** — candidate RTL + verification + formal + xprop + synthesis.
**NOT a replacement for the frozen rtl/r2_vad.sv**; no RTL change to the frozen baseline, no
frozen-model change, no heldout access (`25e6dd39…` stays SEALED), no OpenRAM/SRAM work,
no routed/physical LibreLane run.

Baseline at phase start: HEAD `a1400fa` = origin/cloud/eda-bootstrap (0/0), tracked
worktree clean. Frozen `rtl/r2_vad.sv` sha256 `260983b1ad5195b4d85cb5e7a751b17623e5d4cf65c684945836a7c4b563f141`,
frozen `model/r2_bitexact.py` sha256 `398e7be01931ff9d01344ccec549a53e6cca3f89a4773a811e1e1d2d78814b1b`
(both unchanged at the end — re-checked before every commit). Existing 125 ns SKY130A baseline
(Phase 10B.11/11R, unchanged): 29,853 routed stdcells / 303,376 µm² stdcell / 4,505 sequential
cells / 7,511 repair buffers, ss WNS +7.768 ns, all 9 corners met (`analysis/asic/phase-10b.11/r2_125ns.json`).

## 1. Architecture (C state-partitioned pipeline)

New module `r2_tracker_c` in `rtl/r2_vad_c_pipeline.sv` (the frozen `r2_tracker` in
`rtl/r2_vad.sv` is untouched). Top `r2_vad_c` instantiates the frozen `r2_energy`, `r2_thrs`,
`r2_fsm` **from rtl/r2_vad.sv** (compiled first; no copy, no semantic change) + `r2_tracker_c`.

Parameters: `P_CUT` = p (2..7), `SCHED` = 0 (Schedule A) / 1 (Schedule B), `FLOOR_FORM` =
0 (full post-drain, oracle form) / 1 (top-two shortcut; Schedule A only).

- **Stage 1** (depth p compare-select cells): maintains the ascending p-entry head `H[0..p-1]`.
  Each input cycle reads `x(t) = win[scan]` from the ring (identical ring/append/scan logic as
  the frozen tracker), inserts it (compare-select, keep smallest p), and produces the displaced
  carry `c = max(x, H[0..p-1])`, registered into `c_reg` with valid `c_v`.
- **Stage 2** (depth m = 9−p compare-select cells): maintains the ascending m-entry tail
  `T[0..m-1]` as a full keep-smallest-m insertion of `c_reg` — every cycle with `c_v` set,
  i.e. it consumes the carry from the previous cycle while stage 1 works on the next element
  (II=1). The **drain cycle** consumes the last carry `c(N−1)` (`c_v` cleared afterwards).
- **Final k-th extraction**:
  - full form (oracle): `floor_new = max(H[P−1], T_next[M−1])` — one 31-bit comparator + mux
    (T_next = combinational drained tail in the drain cycle for A, or the registered drained
    tail for B via `kth_reg = max(H[P−1], T[M−1])`).
  - shortcut form (A only): `max(H[P−1], T[M−2], min(T[M−1], c_reg))` reading PRE-drain
    registers (12R.2.1 §3a; the falsified `min(T_max,c)` form is NOT used; a `$fatal` forbids
    `SCHED=1 && FLOOR_FORM=1` because B's decision cycle already reads the drained register —
    the shortcut is a no-op there).
  - Both forms are instantiated in the same module; `FLOOR_FORM` selects which drives
    `floor_new`. `Stage 2` always does the full T update regardless of `FLOOR_FORM`.
- **Schedule A (`SCHED=0`)**: `decide = draining` — the decision (floor_new valid, FSM step,
  thr latch) happens combinationally IN the drain cycle.
- **Schedule B (`SCHED=1`)**: drain cycle updates T only; a separate `deciding` cycle then
  asserts `decide` (reads the registered drained tail).
- Warm-up guard identical to the frozen tracker: `floor_new = floor` while `cnt <= MIN_K`
  (`FLOOR_INIT` semantics preserved; `cnt > 8` => k-th update).
- **Verification telemetry (candidate-side, NOT the frozen planned-length signals)**:
  `busy_cyc` (per-burst counter: cleared at the load edge, +1 per cycle where
  `running || draining || deciding`), `busy_final` (latched at the decide edge = N+1 (A) /
  N+2 (B)), `max_busy_obs` (peak busy_final), `overlap_fault` (sticky:
  `load && (running || draining || deciding)`). Frozen parity signals `overflow_sticky` /
  `max_busy_cycles` (planned cnt_new at load) are kept unchanged in meaning (not used as the
  measured busy counter).
- Structural debug taps `dbg_h0/dbg_htop/dbg_t0/dbg_ttop/dbg_c_v` for formal/xprop (constant
  wiring, no logic).

## 2. p values and schedules evaluated

18 configurations: p ∈ {2..7} × {Schedule A-full, Schedule A-short, Schedule B-full}.
(Schedule B-short is invalid by construction — `$fatal` in the RTL — the shortcut only exists
in the A drain cycle where T_next is combinational.)

## 3. Cycle ledger (N=128; identical to 12R.2.1 §4)

| event | Schedule A | Schedule B |
|---|---|---|
| running (input cycles) | cycles 1..128 | cycles 1..128 |
| stage 2 active | cycles 2..128 (c(0..126)) | cycles 2..128 |
| drain cycle (consumes c(127)) | cycle 129 | cycle 129 |
| decision cycle (`decide=1`) | cycle 129 (draining, combinational) | cycle 130 (`deciding`) |
| floor register update edge | 129→130 | 130→131 |
| FSM step / thr / state latches | edge 129→130 | edge 130→131 |
| done / frame_valid visible | cycle 130 (= N+2) | cycle 131 (= N+3) |
| **active busy cycles (busy_final)** | **129 = N+1** | **130 = N+2** |
| output cycle counted? | NO (busy low) | NO |

Performance: II=1 (one ring element per cycle), one frame per `cnt ≤ 128` burst+1 cycles
inside the 256-clock frame budget (conservative model) / 500 clocks per sample at 16 kHz @125 ns
(12R.2 §4). Same-frame causality: `energy_latched` (set at energy_complete = E0) and the
drained k-th/thresholds are consumed in the same decision cycle.

## 4. RTL / file list

| file | role |
|---|---|
| `rtl/r2_vad_c_pipeline.sv` | NEW candidate: `r2_tracker_c` + `r2_vad_c` (frozen `r2_energy`/`r2_thrs`/`r2_fsm` instantiated from `rtl/r2_vad.sv`) |
| `tests/test_r2c_top.py` | cocotb differential + busy/overlap forensics + reset + sample real-audio |
| `tests/run_r2c_top.py` | build/run one config (parameters via `build(parameters=...)`) |
| `tests/run_r2c_matrix_parallel.sh` | 18-config parallel matrix |
| `formal/r2c_formal.sv` | bounded formal positive harness (structural invariants) |
| `formal/r2c_formal_bad.sv` | negative control (flipped tail-sorted property) |
| `scripts/run-r2c-formal.sh` | formal runner (positive must PASS, negative must FAIL) |
| `scripts/check-r2c-xprop.py` | X/unknown-propagation checks (Icarus 4-state) |
| `scripts/run-r2c-generic-synth.py` | generic Yosys synth matrix (baseline + 18 configs) |
| `scripts/run-r2c-synth-matrix.sh` | LibreLane synth-only matrix (sky130, 125 ns) |
| `asic/sky130/r2_vad_c/config.yaml` | candidate LibreLane config (`--to Yosys.Synthesis`) |
| `analysis/asic/phase-10b.12.1/*.json` | machine-readable results (generic-synth-*, synth-*) |

Frozen files untouched (sha256 re-checked at every commit): `rtl/r2_vad.sv`, `model/r2_bitexact.py`.

## 5. Test commands and seeds

```
# bit-exact matrix (18 configs; R2C_TOP=skip in matrix, 1 config with sample audio separately)
R2C_TOP=skip R2C_NW=10000 R2C_NS=1000 R2C_CF=24 R2C_FRPS=128 R2C_PAR=6 \
    bash tests/run_r2c_matrix_parallel.sh
# single config / real audio sample (12 recordings):
R2C_ONLY=p4_A_full R2C_TOP=sample R2C_NW=256 R2C_NS=15 R2C_FRPS=128 \
    tools/venv/bin/python tests/run_r2c_top.py
# formal:
bash scripts/run-r2c-formal.sh
# xprop:
python3 scripts/check-r2c-xprop.py
# synthesis:
python3 scripts/run-r2c-generic-synth.py
R2C_SYNTH_PAR=4 bash scripts/run-r2c-synth-matrix.sh
```

Seeds (fixed, recorded in `tests/test_r2c_top.py`): `SEED = 121231` — random windows
`random.Random(SEED)`, continuous streams `SEED+1`, reset `SEED+2` (Python `Random`, reproducible).
(cocotb's own random_seed is auto-chosen; DUT stimulus is fully deterministic from these seeds.)

## 6. Bit-exact results

Harness: `tests/test_r2c_top.py` drives `r2_vad_c` with continuous 1-sample/clock streams
(FRAME_LEN=256; also 15% sample_valid holes streams) and compares on EVERY frame_valid pulse
the full tuple against the frozen `model/r2_bitexact.R2Vad`: state, speech_active,
speech_start, speech_end, floor, thr_on, thr_quiet, c_on, hang_cnt, c_rel, frame_energy,
win_count — plus busy_final == burst+1 (A) / burst+2 (B), overlap_fault == 0,
overflow_sticky == 0, frame_valid single-cycle. NOT floor-only.

Per config (tests): directed streams (8 cases incl. release chain, E=2^30 all-min,
monotonic up/dn, duplicate-heavy, zero, full-scale alternating) 403 frames; random windows
10,000 frames; continuous multi-frame streams 1,000 streams (24..31 frames each, 15% invalid
holes in 1/3) ≈ 26k frames; reset-midburst (full window burst reset + fresh recovery 50 frames);
real-audio sample (only p4_A_full, 12 dev recordings, 58,000 frames exact).

| config | directed frames | random-window frames | multi-frame streams | stream frames | result |
|---|---:|---:|---:|---:|---:|
| p2_A_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p2_A_short | 403 | 10000 | 1000 | 25969 | failures=0 |
| p2_B_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p3_A_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p3_A_short | 403 | 10000 | 1000 | 25969 | failures=0 |
| p3_B_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p4_A_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p4_A_short | 403 | 10000 | 1000 | 25969 | failures=0 |
| p4_B_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p5_A_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p5_A_short | 403 | 10000 | 1000 | 25969 | failures=0 |
| p5_B_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p6_A_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p6_A_short | 403 | 10000 | 1000 | 25969 | failures=0 |
| p6_B_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p7_A_full | 403 | 10000 | 1000 | 25969 | failures=0 |
| p7_A_short | 403 | 10000 | 1000 | 25969 | failures=0 |
| p7_B_full | 403 | 10000 | 1000 | 25969 | failures=0 |

## 7. Formal (bounded, yosys 0.52 + yosys-smtbmc + z3)

`formal/r2c_formal.sv` targets `r2_tracker_c` directly with shrunk geometry
(MIN_W=4, MIN_K=2 → depth 3; P_CUT=1 → head 1, tail m=2), Schedule A, full form, depth 20.
Inputs `load`/`load_val` are free; a cadence assumption enforces the audio-rate contract
(no load while busy). Properties proven:
P1 tail ascending (`ttop >= t0`) + head ascending (`htop >= h0`);
P2 `busy == running|draining|deciding`;
P3 phases one-hot;
P4 `overlap_fault` never fires under the cadence assumption;
P5 `done == $past(decide)` (shadow register);
P6 window count non-decreasing;
P7 warm-up guard `floor_new == floor_q` when `cnt <= MIN_K`;
P8 on a decision cycle with `cnt > MIN_K`: `floor_new >= htop` (property (b) boundary);
covers: draining, decide, c_v, post-warm-up done reachable (not vacuous).

- `r2c_formal` (positive): **PASSED**, wall 8.3 s, depth 20
  (`log/phase-10b.12.1/formal-r2c_formal-smtbmc.log`, `runs/formal/r2c_formal.smt2`).
- `r2c_formal_bad` (negative control, tail-sorted property flipped): **FAILED** as required,
  0.2 s (`log/phase-10b.12.1/formal-r2c_formal_bad-smtbmc.log`).

SCOPE note (recorded): formal proves the STRUCTURAL pipeline invariants + throughput
one-hot/no-overlap under the cadence contract for the shrunk geometry. The exact
multiset-conservation / k-th equality is established by the 12R.2 §1 proof (reference-model
numerical check) and by the top-level bit-exact differential (§6). Exact busy_cyc equality is
proven by the differential (busy_final per frame), not restated as a one-cycle-offset-prone
immediate assertion in formal.

## 8. X-propagation (Icarus 4-state, `scripts/check-r2c-xprop.py`)

6 checks, **PASS** (`log/phase-10b.12.1/r2c-xprop-check.log`: `R2CXPROP_RESULT=PASS checks=6 errors=0`):
(1) reset with X inputs → all outputs known + candidate partitions seeded exactly to SENTINEL,
    c_v=0, phases low, telemetry 0;
(2) X data on invalid samples → zero contamination;
(3) recovery after 3 known-sample frames → frame_valid count 3, floor=4,000,000, no X outputs;
(4) illegal FSM state injection 5/6/7 → LISTENING next clock;
(5) no spurious X pulses during recovery;
(6) telemetry never X after a full stream.

## 9. Synthesis results

### 9.1 Generic Yosys (apt Yosys 0.52, same command as Phase 10B.10 anchor)

| config | p | sched | floor | total cells | Δ vs base | FF | ΔFF | tracker ltp | top ltp |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| **baseline r2_vad** | - | - | - | 13,529 | +0 | 4,509 | +0 | 170 | 4 |
| p2_A_full | 2 | 0 | 0 | 13,792 | +263 | 4,567 | +58 | 146 | 4 |
| p2_A_short | 2 | 0 | 1 | 14,159 | +630 | 4,567 | +58 | 126 | 4 |
| p2_B_full | 2 | 1 | 0 | 13,745 | +216 | 4,568 | +59 | 126 | 4 |
| p3_A_full | 3 | 0 | 0 | 13,756 | +227 | 4,567 | +58 | 128 | 4 |
| p3_A_short | 3 | 0 | 1 | 14,134 | +605 | 4,567 | +58 | 108 | 4 |
| p3_B_full | 3 | 1 | 0 | 13,711 | +182 | 4,568 | +59 | 108 | 4 |
| p4_A_full | 4 | 0 | 0 | 13,717 | +188 | 4,567 | +58 | 110 | 4 |
| p4_A_short | 4 | 0 | 1 | 14,076 | +547 | 4,567 | +58 | 90 | 4 |
| p4_B_full | 4 | 1 | 0 | 13,671 | +142 | 4,568 | +59 | 90 | 4 |
| p5_A_full | 5 | 0 | 0 | 13,682 | +153 | 4,567 | +58 | 97 | 4 |
| p5_A_short | 5 | 0 | 1 | 14,030 | +501 | 4,567 | +58 | 97 | 4 |
| p5_B_full | 5 | 1 | 0 | 13,645 | +116 | 4,568 | +59 | 97 | 4 |
| p6_A_full | 6 | 0 | 0 | 13,721 | +192 | 4,567 | +58 | 115 | 4 |
| p6_A_short | 6 | 0 | 1 | 14,066 | +537 | 4,567 | +58 | 115 | 4 |
| p6_B_full | 6 | 1 | 0 | 13,673 | +144 | 4,568 | +59 | 115 | 4 |
| p7_A_full | 7 | 0 | 0 | 13,753 | +224 | 4,567 | +58 | 133 | 4 |
| p7_A_short | 7 | 0 | 1 | 14,224 | +695 | 4,567 | +58 | 133 | 4 |
| p7_B_full | 7 | 1 | 0 | 13,700 | +171 | 4,568 | +59 | 133 | 4 |

Notes: baseline FF=4,509; candidate FF +58 (A) / +59 (B) = pipeline state +33/+34
(`c_reg` 31 + `c_v` 1 + `draining` 1 [+ `deciding` 1 for B]) + verification telemetry 25
(`busy_q` 8, `busy_fin` 8, `max_obs` 8, `overlap_q` 1). The tracker ltp (longest topological
path, generic cell levels) drops from 170 (baseline 9-deep cascade) to 90–146 depending on p;
best p4_A_short and p4_B_full = 90. Shortcut form trades ~+300–500 generic cells for shallower
depth at p ≤ 4 (at p ≥ 5 it is even or worse in cells; at p4 it cuts ltp 110→90).
All generic cells/ltp are generic-gate proxies, NOT sky130 results.

### 9.2 LibreLane synthesis-only (same toolchain/library/clock as 10B.11 baseline: LibreLane
3.0.19 nix-shell, sky130A sky130_fd_sc_hd, Yosys 0.62, CLOCK_PERIOD=125 ns, stopped at
`Yosys.Synthesis` — synthesis only, NO P&R, NO routed/PPA claims, NO STA)

| config | cells | Δcells | area µm² | Δarea | seq area µm² | Δseq |
|---|---:|---:|---:|---:|---:|---:|
| **baseline r2_vad (125ns)** | 15,547 | +0 | 214,499.5 | +0 | 95,823.2 | +0 |
| p2_A_full | 15,908 | +361 | 218,124.2 | +3,624.7 | 97,056.8 | +1,233.7 |
| p2_A_short | 16,248 | +701 | 220,458.9 | +5,959.5 | 97,056.8 | +1,233.7 |
| p2_B_full | 15,764 | +217 | 216,744.1 | +2,244.7 | 97,078.1 | +1,255.0 |
| p3_A_full | 16,027 | +480 | 218,793.6 | +4,294.1 | 97,056.8 | +1,233.7 |
| p3_A_short | 15,976 | +429 | 218,933.7 | +4,434.3 | 97,056.8 | +1,233.7 |
| p3_B_full | 15,914 | +367 | 217,562.4 | +3,062.9 | 97,078.1 | +1,255.0 |
| p4_A_full | 15,880 | +333 | 217,972.8 | +3,473.3 | 97,056.8 | +1,233.7 |
| p4_A_short | 16,227 | +680 | 221,004.5 | +6,505.0 | 97,056.8 | +1,233.7 |
| p4_B_full | 15,964 | +417 | 218,403.2 | +3,903.7 | 97,078.1 | +1,255.0 |
| p5_A_full | 16,035 | +488 | 218,901.2 | +4,401.7 | 97,056.8 | +1,233.7 |
| p5_A_short | 16,041 | +494 | 219,096.4 | +4,596.9 | 97,056.8 | +1,233.7 |
| p5_B_full | 15,889 | +342 | 217,574.9 | +3,075.4 | 97,078.1 | +1,255.0 |
| p6_A_full | 16,103 | +556 | 219,470.5 | +4,971.0 | 97,056.8 | +1,233.7 |
| p6_A_short | 16,141 | +594 | 219,722.0 | +5,222.5 | 97,056.8 | +1,233.7 |
| p6_B_full | 16,116 | +569 | 218,928.7 | +4,429.2 | 97,078.1 | +1,255.0 |
| p7_A_full | 16,268 | +721 | 220,403.9 | +5,904.4 | 97,056.8 | +1,233.7 |
| p7_A_short | 16,169 | +622 | 220,128.6 | +5,629.1 | 97,056.8 | +1,233.7 |
| p7_B_full | 15,804 | +257 | 217,039.4 | +2,539.9 | 97,078.1 | +1,255.0 |

Notes: baseline sky130 synthesis: 15,547 cells / 214,499.5 µm² / sequential 95,823.2 µm²
(RUN_2026-12-26_16-28-44, 06-yosys-synthesis/reports/stat.json). Candidate deltas are
synthesis-stage only; routed PPA (placement/routing/repair-buffer/stdcell area) is UNMEASURED
and requires a separate 125 ns LibreLane run.

Summary of §9.2: every candidate config is LARGER than baseline at synthesis stage:
+217 … +721 cells, +2,244.7 … +6,505.0 µm² (+1.05% … +3.03%). Sequential area delta is exactly
+1,233.7 µm² (A) / +1,255.0 µm² (B) = 21.27 µm²/FF × 58 / 59 FF (matches §9.1 FF delta).
Lowest absolute area deltas: p2_B_full +2,244.7 (+1.05%), p7_B_full +2,539.9 (+1.18%),
p3_B_full +3,062.9 (+1.43%), p5_B_full +3,075.4 (+1.43%), p4_A_full +3,473.3 (+1.62%).
No config showed a synthesis-area decrease. The gain is logic depth (generic ltp), not area.

### 9.3 Comparator / mux structure

- insertion networks: p compare-select cells (stage 1) + m compare-select cells (stage 2) per
  cycle (each 31-bit `<` + 2:1 mux), total 9 cells/cycle — SAME total as the baseline 9-deep
  cascade, but split into two independent cones of depth p and m = 9−p.
- final k-th: full form = 1 × 31-bit comparator + 2:1 mux (per 12R.2 §3); shortcut form =
  1 min + 2 max comparators (3 comparators) but reading registered tail entries only.
- registry muxes: `H`/`T` arrays are plain register arrays with per-entry input muxes from the
  compare-select result (same structure as the baseline `L`).

## 10. Open issues / risks

1. No routed PPA and no STA: synthesis-stage only; the 125 ns timing closure evidence for the
   candidate does not exist yet (needs a separate LibreLane run).
2. The candidate adds 25 telemetry FFs (busy_q/busy_fin/max_obs/overlap_q) — verification
   only; a production candidate should drop them (delta would be +33/+34 FF).
3. Shortcut form's benefit is limited to p ≤ 4 (and p5 tie): it removes the decision
   comparator from the T_next cascade output, but the cascade still exists for the state
   update. In generic cells it costs more than the full form at every p.
4. Formal is bounded (depth 20) on shrunk geometry; the full-geometry k-th equality rests on
   the 12R.2 proof + differential, not on a full-size proof.
5. Schedule B-short is not implemented (invalid by construction).
6. The first cocotb matrix run was discarded after discovering that cocotb 2.0 `build()`
   resets `build_args` from its parameter (so `-G` flags set via attribute were dropped);
   the matrix was re-run after switching to `build(parameters=...)`. No result from the first
   run is used.

## 11. Recommendation

**All functional/formal/xprop gates passed** (see §6–§8). Per the §6 acceptance gate of the
task book, the candidate has: bit-exact PASS on 18 configs; formal positive PASS + negative
control FAIL; xprop PASS; II=1 by structure + busy_final exactly N+1/N+2 in every frame;
overlap_fault 0 everywhere; reproducibility (scripts + seeds + JSONs committed).

Best configuration from generic synthesis depth: **p=4 / Schedule A-short (ltp 90) or
p=4 / Schedule B-full (ltp 90, fewer cells)**; p=5_B_full has the fewest generic cells (13,645).
From the sky130 synthesis table, the lowest area-delta configs are the Schedule B-full family
(p2_B_full +1.05%, p7_B_full +1.18%, p3_B_full/p5_B_full +1.43%) — across all p, Schedule B
beats the A-short variant on cell count and area, while giving the same or better generic ltp.

**Physical implementation (125 ns SKY130A LibreLane routed run) is NOT started and needs a
separate approval.** The 12R.2 optimization objective was routed AREA reduction; at synthesis
stage every candidate is 1.05–3.03% LARGER than the frozen baseline (no config decreases
area), while the logic depth drops (generic ltp 170 → 90–146). Also the 25 telemetry FFs are
verification-only and would be removed in a production build (+33/+34 FF remaining). So the
evidence supports a candidate only if the goal is timing headroom / repair-buffer reduction
(hypothesis, UNMEASURED at 125 ns) — not area reduction. A routed 125 ns run is the only way
to settle that; whether to spend it is a separate user decision.

## 12. Evidence ledger

- `rtl/r2_vad_c_pipeline.sv`; `tests/test_r2c_top.py`, `tests/run_r2c_top.py`;
  `formal/r2c_formal.sv`, `formal/r2c_formal_bad.sv`; `scripts/run-r2c-formal.sh`,
  `scripts/check-r2c-xprop.py`, `scripts/run-r2c-generic-synth.py`, `scripts/run-r2c-synth-matrix.sh`.
- logs: `log/phase-10b.12.1/` (matrix-*.log, formal-*-smtbmc.log, r2c-xprop-check.log,
  synth-*.log, synth-matrix-status.txt).
- machine-readable: `analysis/asic/phase-10b.12.1/generic-synth-*.json`, `synth-*.json`,
  `cocotb-matrix-summary.json` (18 configs: frames/streams/failures).
- baseline refs: `analysis/asic/phase-10b.11/r2_125ns.json`, `log/phase-10b.10/r2-synth.log`,
  `docs/phase-10b.12r.2-proof-corrections.md` (12R.2.1).
