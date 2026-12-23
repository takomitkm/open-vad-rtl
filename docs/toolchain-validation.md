# Toolchain Validation — Open VAD RTL

**Phase 2A status: COMPLETE — the apt front-end toolchain is installed and every smoke test below was executed and
passed.** No test in this document is reported as passing unless the recorded command ran and produced the result
shown. Formal verification is exercised through `yosys` + `yosys-smtbmc` + `z3`; SymbiYosys (`sby`) itself is not
installed (see §6).

## 1. Environment

| Item | Value |
|---|---|
| Host | Ubuntu 24.04.5 LTS, x86_64, 2 vCPU |
| Memory | 3.8 GiB total (2823 MB available during the tests) |
| Workspace | persistent CFS, 10 P free; root overlay 52 G free |
| Backend | `EDA_BACKEND=apt` (Ubuntu native packages) |
| Git | branch `cloud/eda-bootstrap` created from the unborn `main`; no commit, no push, no identity configured |

## 2. Installation (exact commands)

```
apt-get update                                             # exit 0, fetched 7 919 kB in 2 s
apt-get install -y --no-install-recommends verilator iverilog yosys z3
                                                           # first attempt exit 100, retry exit 0
python3 -m venv tools/venv                                 # already present; reused, not recreated
tools/venv/bin/pip install "cocotb==2.0.1" "pytest==8.4.2" # already satisfied; venv untouched
```
`log/apt-update.log`, `log/apt-install.log` (first attempt, exit 100), `log/apt-install2.log` (retry, exit 0) hold
the output. The first attempt failed with `403  Forbidden` for every `.deb` on
`http://mirrors.tuna.tsinghua.edu.cn/ubuntu` although `curl -r 0-1024` returned `206` for the same URL; the retry
completed and 11 packages were installed.

## 3. Installed versions (recorded, not assumed)

| Component | Version string | Source |
|---|---|---|
| verilator | `5.020-1` / `Verilator 5.020 2024-01-01 rev (Debian 5.020-1)` | `dpkg-query`, `verilator --version` |
| iverilog | `12.0-2build2` / `Icarus Verilog version 12.0 (stable) ()` | `dpkg-query`, `iverilog -V` |
| yosys | `0.33-5build2` / `Yosys 0.33 (git sha1 2584903a060)` | `dpkg-query`, `yosys --version` |
| yosys-abc | `0.33-5build2` | `dpkg-query` |
| z3 | `4.8.12-3.1build1` / `Z3 version 4.8.12 - 64 bit` | `dpkg-query`, `z3 --version` |
| yosys-smtbmc | `/usr/bin/yosys-smtbmc` (ships with the `yosys` package) | `command -v` |
| sby / symbiyosys | **not installed** — no apt candidate | `apt-cache policy`, `command -v` |
| cocotb / pytest / python (venv) | `2.0.1` / `8.4.2` / `3.12.3` | venv imports |

`log/versions.txt` is the machine-readable manifest produced by `scripts/versions.sh`.

## 4. Smoke tests — all executed

Sources and logs live in `runs/smoke-2a/` and `log/`. DUT: `counter.sv`, a 4-bit synchronous up counter with
synchronous reset; the testbench deasserts reset one step after a clock edge and checks the value after 8 further edges.

| # | Test | Command | Exit | Result |
|---|---|---|---|---|
| A | Icarus compile | `iverilog -g2012 -o tb.vvp tb.sv counter.sv` | 0 | — |
| A | Icarus simulate | `vvp tb.vvp` | 0 | `SMOKE_RESULT=PASS q=8` |
| B | Verilator lint | `verilator --lint-only -Wall --top-module counter counter.sv` | 0 | 0 warnings, 0 errors |
| B | Verilator build | `verilator --binary --timing -o vsim --top-module tb tb.sv counter.sv` | 0 | binary `obj_dir/vsim` produced |
| B | Verilator run | `./obj_dir/vsim` | 0 | `SMOKE_RESULT=PASS q=8` |
| C | Yosys synthesis | `yosys -p "read_verilog -sv counter.sv; synth; stat"` | 0 | 7 wires, 16 wire bits, 0 memories, **10 cells** |
| D | cocotb + Icarus | `tools/venv/bin/python run_cocotb.py` | 0 | `TESTS=1 PASS=1 FAIL=0 SKIP=0` |
| E | Formal, bounded | `yosys -q -p "read_verilog -formal -sv formal_counter.sv counter.sv; prep -top counter_fv; write_smt2 design.smt2"` then `yosys-smtbmc -s z3 -t 20 design.smt2` | 0 / 0 | `Status: PASSED` at depth 20 |
| E | Formal negative control | same flow with `formal_counter_bad.sv` (property `q == expected + 1`, false) | 0 / **1** | `Assert failed in counter_fv_bad … Status: FAILED` |

Yosys cell counts from `log/2a-yosys.log`:

| Cell type | Count |
|---|---|
| `$_SDFF_PP0_` | 4 |
| `$_AND_` | 2 |
| `$_XOR_` | 3 |
| `$_NOT_` | 1 |
| **total** | **10** |

Yosys reported no warnings on this design. The formal property source is preserved in
`runs/smoke-2a/formal_counter.sv` (reset-driven equivalence between the DUT and a reference counter, plus a
`q == 0` check while reset is asserted); the negative control is `runs/smoke-2a/formal_counter_bad.sv`. Proof logs:
`log/2a-formal-yosys.log`, `log/2a-formal-smtbmc.log`, `log/2a-formal-bad-yosys.log`, `log/2a-formal-bad-smtbmc.log`.

### 4.1 Issues found while building the tests (all fixed, all tool-side correct)

| Symptom | Cause | Fix |
|---|---|---|
| Icarus and Verilator gave `q=9` instead of `q=8` | reset deasserted in the same simulation time step as a clock edge → race between the testbench and the DUT `always` block | sample 1 ns after each edge (`repeat (n) @(posedge clk); #1;`) |
| cocotb `ValueError: Bad period: Unable to accurately represent 10(ns) with the simulator precision of 1e0` | no timescale in the HDL, so Icarus defaulted to 1 s precision | add `` `timescale 1ns/1ps `` to the HDL files |
| Verilator `%Warning-TIMESCALEMOD` → `%Error: Exiting due to 1 warning(s)` | one module had a timescale and another did not | give every HDL file the same timescale |
| Yosys `syntax error, unexpected TOK_ID` | `read_verilog` was given SystemVerilog without `-sv` | `read_verilog -sv` |
| `yosys-smtbmc` reported `BMC failed` on the DUT's own `ifdef FORMAL` assertion | `$past(q)` referenced the unconstrained initial state, so the assertion was not true in the formal model | properties moved out of the DUT into a harness with an explicit reset sequence and a reference model |

## 5. Resources

| Item | Measured |
|---|---|
| Memory available during tests | 2823 MB of 3899 MB |
| Root filesystem | 52 G free (46 % used) |
| Workspace | 10 P free |
| `tools/` (venv only; no suite, no archive) | 45 MB |
| `runs/` (smoke tests) | 676 KB |
| `log/` | 100 KB |
| Large temporary downloads left behind | none — the corrupt 2026-12-20 suite archive and its partial tree were deleted |

## 6. Reproduce / re-check

```
scripts/bootstrap-apt.sh                 # update + install + venv + versions + check (idempotent)
bash scripts/check-tools.sh              # exit 0 verified in this phase
scripts/versions.sh --out log/versions.txt
```
`check-tools.sh` was executed in this phase and printed `backend=apt exit=0` with all seven binaries resolved
(`verilator`, `iverilog`, `vvp`, `yosys`, `yosys-abc`, `yosys-smtbmc`, `z3`) plus `cocotb 2.0.1 python 3.12.3`.

## 7. Gaps and limitations

- **SymbiYosys is not installed.** Ubuntu 24.04 has no `symbiyosys`/`sby` package. The available formal path is
  `yosys` + `yosys-smtbmc` + `z3` (bounded BMC), which is documented and was tested with a positive and a negative case. `sby` 0.53
  source is present at `tools/sby-src/sby-0.53` but not installed: it has no `setup.py`/`pyproject.toml` and its
  `make install` expects the python3 share directory of a full Yosys/SymbiYosys distribution. Installing it is future
  work, not a current requirement.
- Formal coverage is a bounded depth-20 BMC on a 4-bit counter; nothing here proves larger designs or unbounded
  properties.
- No ASIC back end, no P&R, no PDK, no GUI — by design for this host.
- Verilator's `--binary` simulation and the cocotb run were executed with the default single-thread settings; parallel
  build jobs were not exercised.
- The apt packages live in the container filesystem: after container recycling they must be reinstalled with
  `scripts/bootstrap-apt.sh`. Phase-1 reports and `tools/venv` are in the persistent workspace.
- Untested in this phase: `verilator --coverage`, Yosys `abc9` mapping to a real technology library, cocotb with
  Verilator as the simulator, and any VAD RTL.
