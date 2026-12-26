# Phase 10B.11 — R2 SKY130A / LibreLane Mapping & PPA Evaluation

Status: **IN PROGRESS** (fill measured cells below once scenario runs complete; every number
must trace to a file under the run dir — nothing transcribed from generic synthesis or estimates).
Scope per task book: evaluation only; no algorithm/RTL change; heldout-v2 stays SEALED.

## 0. Baseline protection (checked 2026-12-26, all PASS)

| item | expected | observed |
|---|---|---|
| HEAD / remote | 273e32a = origin, clean | 273e32a=origin, porcelain empty (config commits da6c9ad/ccbe116 follow on top, no history rewrite) |
| heldout-v2 manifest SHA | 25e6dd39… (sealed, never read) | 25e6dd39fd612f4c3e07ee0a672133c0bb1a3022a3174c7ac78609ed803148e6 |
| rtl/pcm_vad.sv | 42b723f2… | match |
| model/pcm_vad_model.py | 65085983… | match |
| analysis/benchmark/event_metrics_v2.py | 3ee959e1… | match |
| model/r2_bitexact.py | 398e7be0… | match |
| Nix / LibreLane / PDK | 2.35.4 / 3.0.19 / sky130A | shell live (Yosys 0.62, OpenROAD dcf36133); PDK 8afc8346… under ~/.ciel |

## 1. Design audit (from rtl/r2_vad.sv, SHA 260983b1…)

- Top = `r2_vad`, parameters all at the frozen R2 spec values (FRAME_LEN=256, MIN_W=128,
  MIN_K=8, ONSET/HANG/RC=3/16/8, R tied 0, shifts k_on=2/k_sus=1, clamps 1e6/250k/16M).
- Single clock domain `clk`, synchronous active-low reset `rst_n`; I/O = baseline handshake plus
  debug ports (floor/thr/state/counters/throughput forensics) — ALL ports stay on the mapped top
  (no wrapper stripping; LibreLane sees the full module).
- Yosys `proc; check`: **zero inferred latches**; every always_ff has clk+rst; the only
  combinational feedback-free loops are the intentional debug assigns.
- Unconstrained clocks: none (one clock, constrained via CLOCK_PORT=clk).
- Min-tracker burst: 128-cycle scan per frame (energy datapath continues in parallel); NOT a
  memory macro — the 128×31 ring is flops (3,968 DFFs) by construction, so the mapped design has
  **0 SRAM macros** (design__instance__count__macros must be 0 — verified below).
- Generic-synth consistency anchor (Phase 10B.10, Yosys 0.52): 13,529 cells / 4,509 FFs;
  same-source Yosys 0.62 (nix-shell) cross-check: 13,630 cells (+101 = tool-version delta),
  tracker LTP 170 unchanged, energy LTP 44–45.

## 2. Flow setup

- Config: `asic/sky130/r2_vad/config.yaml` — DESIGN_NAME r2_vad; VERILOG_FILES = the RTL verbatim
  (no wrapper); CLOCK_PORT clk; default CLOCK_PERIOD 100 ns. PDK sky130A rev 8afc8346…,
  SCL sky130_fd_sc_hd, corners as shipped by the PDK (9: {min,nom,max}×{ss_100C_1v60,
  tt_025C_1v80, ff_n40C_1v95}); worst setup corner observed: max_ss_100C_1v60.
- I/O constraints: none beyond the clock (no false paths, no input/output delays) — internal
  clock-to-clock assessment, same convention as the Phase 10A/10B mapping runs.
- Runner: `scripts/asic/run-10b11-r2-scenarios.sh` (sequential; per-run log keeps `/usr/bin/time -v`
  wall + max RSS; period→RUN dir map in log/phase-10b.11/scenario-map.txt).
- Scenarios: **20 / 50 / 100 ns** (20 = the Phase 10A assumed target that the baseline missed at
  −1.85 ns; 50/100 = the two periods where the baseline/advanced designs had clean or known
  behaviour). Additional 200 ns only if needed to bracket closure.
- Extractor: `scripts/asic/extract-10b11-metrics.py` (self-tested against the baseline run:
  reproduces its recorded seq=87 / stdcells=2721 / area 23641.4 / WNS −1.8546 exactly).

## 3. Stage execution (per scenario)

Legend: PASS = step dir exists with non-empty outputs and flow continued; FAIL = step failed and
what was skipped after it; BLOCKED = environment limit. A synthesis-only result is NEVER presented
as routed PPA.

### 20 ns (RUN TBD)
TBD — fill from steps JSON + flow.log: synthesis / floorplan / GP / DP / CTS / GR / DR / STA /
GDS / DRC / LVS + exit code. Expected: completes but setup-violates (170-level tracker burst path
cannot close 20 ns on hd cells); violations recorded honestly.

### 50 ns (RUN TBD)
TBD.

### 100 ns (RUN TBD)
TBD.

## 4. Measured results (SKY130A, routed)

### 4.1 Area & cells
| metric | generic (10B.10, Yosys 0.52) | 10B.9 estimate | SKY130A measured (TBD) |
|---|---:|---:|---:|
| cells | 13,529 | — (est ~2.1k comb + 4.37k FF) | TBD stdcell count |
| FFs | 4,509 | ≈4,370 (ring 3,968 + L 279 + ctrl) | TBD sequential count/area |
| comb area | — | — | TBD |
| total stdcell area | — | est +15k–25k µm² vs baseline core | TBD |
| die/core/utilization | — | — | TBD |
| SRAM macros | 0 (by construction) | optional register-file path | TBD must-be-0 |

### 4.2 Timing
TBD per scenario: clock period; setup WNS/TNS by corner; hold WNS/TNS; critical-path
start→end with cell-by-cell summary (expected worst = the tracker insertion network or its
floor_new→thr→c_on continuation; the generic ltp says the 170-level tracker burst path dominates);
max-slew/max-cap violations; whether the constraint was met.

### 4.3 Route / signoff
TBD: DRC (magic/klayout), LVS (netgen), XOR, antenna, congestion/overflow, wirelength, buffer
counts, wall time + peak RSS per scenario.

## 5. Three-way comparison (generic measured / 10B.9 estimate / sky130 measured)

TBD — table with strictly separated units (generic cell count ≠ stdcell count ≠ area µm²).

## 6. Conclusions / open issues

TBD: does R2 close audio-rate timing on sky130_hd with margin; area vs estimate band
(+15k–25k µm² vs baseline core); any stage BLOCKED/FAILED; follow-ups (ring as SRAM macro,
tracker network pipelining if a faster product clock is ever required).
