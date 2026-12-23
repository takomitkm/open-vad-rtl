# Verification — PCM VAD baseline (Phase 3)

All results below were produced by the commands shown, in the Phase 2A toolchain
(`EDA_BACKEND=apt`): Verilator 5.020-1, Icarus Verilog 12.0-2build2, cocotb 2.0.1 with
pytest 8.4.2 (venv Python 3.12.3), Yosys 0.33-5build2, `yosys-smtbmc` with Z3 4.8.12-3.1build1.
SymbiYosys is not installed; bounded model checking is run directly through `yosys-smtbmc`.

## Commands and results

| # | Command | Exit code | Log |
|---|---|---|---|
| 1 | `bash scripts/check-tools.sh` | 0 (`backend=apt`) | `log/check-tools.log` |
| 2 | `bash scripts/run-tests.sh` | **0** | `log/run-tests.out` (and `log/run-tests-2.out` for the repeat run) |
| 3 | `bash scripts/run-formal.sh` | **0** | `log/run-formal.out` |

`scripts/run-tests.sh` runs four stages and reports each exit code:

| Stage | Command (as run by the script) | Exit | Log |
|---|---|---|---|
| 1/4 Verilator lint | `verilator --lint-only -Wall --top-module pcm_vad rtl/pcm_vad.sv` | 0, **0 warnings / 0 errors** | `log/lint.log` |
| 2/4 Icarus | `iverilog -g2012 -o runs/obj_dir/pcm_vad_tb.vvp tb/pcm_vad_tb.sv rtl/pcm_vad.sv` then `vvp` | 0 / 0, `TB_RESULT=PASS frames=7 starts=1 ends=1 errors=0` | `log/iverilog.log` |
| 3/4 cocotb | `tools/venv/bin/python tests/run_cocotb.py` | 0, `== cocotb summary: modules=5 failing=0` | `log/cocotb.log` |
| 4/4 Yosys | `yosys -p "read_verilog -sv rtl/pcm_vad.sv; synth -top pcm_vad; stat"` | 0 | `log/synth.log` |

The suite was run twice (`log/run-tests.out`, `log/run-tests-2.out`); both runs give identical
stage exit codes, the same test counts and the same synthesis cell count, so the flow is
reproducible.

## Cocotb test inventory (30 tests, 5 modules, 0 failures)

```
** TESTS=6 PASS=6 FAIL=0 SKIP=0                            22596.01           0.32      71061.13  **
test_frame: PASS
** TESTS=11 PASS=11 FAIL=0 SKIP=0                                    72011.01           1.01      71052.30  **
test_energy: PASS
** TESTS=11 PASS=11 FAIL=0 SKIP=0                              264041.01           4.09      64611.27  **
test_fsm: PASS
** TESTS=1 PASS=1 FAIL=0 SKIP=0                        138351.00           2.10      65839.68  **
test_random: PASS
** TESTS=1 PASS=1 FAIL=0 SKIP=0                        1941.00           0.04      51383.14  **
test_alt_params: PASS
```

* Default configuration (`FRAME_LEN=256`, `ONSET_THRESH=1000000`, `OFFSET_THRESH=250000`,
  `ONSET_FRAMES=3`, `OFFSET_FRAMES=5`): `test_frame` (6), `test_energy` (11), `test_fsm` (11),
  `test_random` (1) = 29 tests.
* Alternative parameter build (`FRAME_LEN=64`, `ONSET_FRAMES=1`, `OFFSET_FRAMES=2`):
  `test_alt_params` (1 test) — the same RTL with different parameters, built as a separate
  cocotb build directory (`runs/sim_build/alt`).
* `test_random` uses deterministic seeds 1, 2, 3; each seed resets the DUT first and compares
  every frame against the independent Python model, including `frame_valid`, energy,
  `speech_active`, `speech_start`, `speech_end` and the internal counters.
* These are synthetic streams. They are **not** a substitute for real-speech evaluation, and
  no accuracy claim is made from them.

## Formal verification (`scripts/run-formal.sh`, yosys-smtbmc + z3, bound 24 steps)

| Harness | Purpose | Result |
|---|---|---|
| `formal/vad_formal.sv` | positive properties on `pcm_vad` with `FRAME_LEN=4`, `ONSET_FRAMES=2`, `OFFSET_FRAMES=2` | `Status: PASSED` (exit 0) |
| `formal/vad_formal_bad.sv` | negative control: asserts the false property `frame_energy > 0` | `Status: FAILED` (non-zero exit, as designed) |

Properties discharged in the positive harness:

* one clock after reset is applied the detector is idle and emits no event;
* `speech_start` and `speech_end` are mutually exclusive;
* `speech_start` and `speech_end` are single-cycle pulses (never high in two consecutive cycles);
* `speech_active` changes only in a cycle that carries `speech_start` or `speech_end`;
* `frame_valid` occurs only on a cycle that carried an accepted sample;
* a frame ends exactly every `FRAME_LEN` accepted samples (frame cadence).

Reset assumptions: the harness holds `rst_n` low in the initial state, releases it at the
first edge, and does not check step 0, where the register state of the DUT is unconstrained in
the formal model. Previous-cycle values are held in harness registers with explicit initial
values (`past_valid`, `past_valid2`, `p_start`, `p_end`, `p_active`); no `$past` of an
uninitialized register is used.

**Limits of this result.** This is a *bounded* proof: it holds for 24 clock steps with a
reduced frame length, not for unbounded time and not for the default 256-sample parameters.
The negative control shows the flow really can fail a property, but it does not turn the
bounded pass into full correctness. Reset behaviour and multi-frame sequences are covered by
simulation as well.

## Synthesis summary (Yosys `synth`, default parameters)

```
   Number of wires:               2029
   Number of wire bits:           2251
   Number of public wires:          19
   Number of public wire bits:     241
   Number of memories:               0
   Number of memory bits:            0
   Number of processes:              0
   Number of cells:               2129
     $_ANDNOT_                     691
     $_AND_                        161
     $_MUX_                          2
     $_NAND_                        68
     $_NOR_                        140
     $_NOT_                         81
     $_ORNOT_                      112
     $_OR_                         167
     $_SDFFE_PN0P_                  84
     $_SDFF_PN0_                     2
     $_SDFF_PP0_                     1
     $_XNOR_                       205
     $_XOR_                        415
```

Register count: **87 flip-flops**, all synchronous-reset (`$_SDFFE_PN0P_` 84, `$_SDFF_PN0_` 2, `$_SDFF_PP0_` 1) — the accumulator, the 8-bit frame index, the FSM state, the two confirmation counters, the energy register and the output registers. The remaining 2042 cells are combinational (add, compare, multiplex, invert). There are no asynchronous-reset cells and no vendor primitives; every cell type is a generic Yosys cell.

* Memories inferred: **0** (no `$mem`, no RAM/ROM inference; the design is registers plus
  combinational logic).
* These cell counts are generic Yosys cells for the default parameter set. They are **not**
  transistor counts, gate counts or physical chip area, and no area or power claim is made.
* No vendor- or FPGA-specific primitive is instantiated; the RTL is portable.

## Known verification gaps

* No real-speech corpus, no SNR sweep, no accuracy/robustness measurement.
* No equivalence checking against a synthesized netlist, no post-synthesis simulation.
* No unbounded formal proof, no SymbiYosys/`sby` flow (not installed in this environment).
* Only the default and one alternative parameter set are built; other parameter combinations
  are lint-clean by construction but not simulated.
