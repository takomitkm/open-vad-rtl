# Local WSL2 Validation

## Scope

This report records the local reproduction of the cloud Phase 3 / Phase 3.1 baseline. No RTL functional development was performed. The source handoff directory was preserved.

## Acceptance summary

| # | Criterion | Result |
|---|---|---|
| 1 | Handoff checksum validated or missing status documented | Partial/pass: computed SHA-256 matches `cloud-handoff.md`; standalone `.sha256` manifest absent |
| 2 | All source and review files restored | Pass |
| 3 | Git branch and metadata preserved | Pass |
| 4 | Local toolchain installation reproducible | Pass with documented Ubuntu 26.04 / Python 3.12 source-build deviations |
| 5 | Cocotb and pytest imports succeed | Pass (3.12.11 / 2.0.1 / 8.4.2) |
| 6 | `scripts/check-tools.sh` succeeds | Pass, exit 0 |
| 7 | `scripts/run-tests.sh` succeeds | Pass, exit 0 (twice, excluding the initial libpython environment failure documented below) |
| 8 | `scripts/run-formal.sh` succeeds with correct semantics | Pass after Yosys 0.52 compatibility adjustment; positive PASSED, negative FAILED, wrapper exit 0 |
| 9 | Yosys synthesis completes | Pass, 0 warnings |
| 10 | Local baseline compared with cloud evidence | Pass; differences documented |
| 11 | Regression passes a second time | Pass |
| 12 | No unreviewed RTL modifications | Pass; `rtl/` byte-identical to archive |

## Command record and exit codes

All commands were run from `~/workspace/open-vad-rtl` in WSL `Ubuntu`.

| Command | Exit | Evidence |
|---|---:|---|
| `sha256sum open-vad-rtl-cloud-handoff.tar.gz` | 0 | `log/local-archive-sha256.txt` |
| `gzip -t open-vad-rtl-cloud-handoff.tar.gz` | 0 | restoration inventory |
| `tar -xzf … -C ~/workspace/open-vad-rtl` | 0 | restoration inventory |
| `bash scripts/check-tools.sh` | 0 | `log/local-check-tools.out` |
| `bash scripts/versions.sh` | 0 | `log/local-versions.txt` |
| `bash scripts/run-tests.sh` (first attempt) | 1 | `log/local-run-tests-initial-failed.out`: cocotb could not find libpython |
| `bash scripts/run-tests.sh` (valid baseline) | 0 | `log/local-run-tests-1.out` |
| `bash scripts/run-tests.sh` (repeat) | 0 | `log/local-run-tests-2.out` |
| `bash scripts/run-formal.sh` (first attempt) | 1 | `log/local-run-formal-initial-failed.out`: Yosys 0.52 exported no assertions; negative control falsely PASSED |
| `bash scripts/run-formal.sh` (after documented script adjustment) | 0 | `log/local-run-formal.out` |
| Icarus directed edge TB | 0 | `log/local-review-edge-iverilog.log`: `EDGE_RESULT=PASS frames=9 errors=0` |
| Python model self-check | 0 | `log/local-model-selfcheck.log`: `energy 1000000 frame_valid True` |

## Regression details

`scripts/run-tests.sh` result on both valid runs:

- Verilator lint: exit 0, 0 warnings/errors
- Icarus TB: `TB_RESULT=PASS frames=7 starts=1 ends=1 errors=0`
- cocotb: `modules=7 failing=0`
- Yosys synthesis: exit 0, 0 warnings
- Overall: exit 0

The valid results were deterministic across the two complete runs. The only source change in the worktree was `scripts/run-formal.sh` (toolchain compatibility). `rtl/`, `model/`, `tb/`, `formal/`, and `tests/` were byte-identical to a clean re-extraction after all runs, excluding generated `tests/results.xml` and `__pycache__`.

## Formal details

After the Yosys 0.52 adjustment:

- `vad_formal` (FRAME_LEN=4, depth 24): `Status: PASSED`, wall 1.9 s, max RSS 47.0 MB
- `vad_formal_bad` (negative control, depth 24): `Status: FAILED`, wall 0.1 s, max RSS 34.3 MB
- `run-formal.sh`: exit 0
- These are bounded results only, not unbounded proofs.
- Optional `FORMAL_ARITH64=1` / `FORMAL_ARITH=1` harnesses were not run, matching the cloud must-pass set and the instruction not to repeat long-running/incomplete proofs.

## Synthesis comparison

| Metric | Cloud | Local Yosys 0.52 | Difference |
|---|---:|---:|---|
| Cells | 2129 | 2135 | +6 |
| Memories | 0 | 0 | 0 |
| Wires | 2029 | 2035 | +6 |
| Flip-flops (`$_SDFFE_PN0P_` 84 + `$_SDFF_PN0_` 2 + `$_SDFF_PP0_` 1) | 87 | 87 | 0 |
| Warnings | 0 | 0 | 0 |

Source RTL and synthesis script options were unchanged; the difference is attributed to the newer Yosys version and its internal cell/optimization choices. No RTL change was made to force cell-count equality.

## Environment deviations and resolutions

- Ubuntu 26.04 LTS instead of 24.04.5 LTS.
- Python 3.14.4 system default instead of 3.12.3; cocotb 2.0.1 rejects 3.14. Built Python 3.12.11 from source outside the worktree and used `tools/venv`.
- Initial venv lacked a shared `libpython3.12.so`; cocotb failed with `Unable to find libpython`. Rebuilt Python with `--enable-shared` and recreated the venv; regression then passed.
- Yosys 0.52 changed formal SMT2 assertion emission. Added a documented local compatibility step to `scripts/run-formal.sh`; no formal harness source was changed.

## Final verdict

**The local WSL2 environment reproduces the cloud baseline functionally**: lint, Icarus TB, 7/7 cocotb modules, bounded formal positive proof, negative-control failure, and synthesis completion all match the cloud baseline semantics. Exact tool versions and Yosys cell count differ due to the newer Ubuntu/Yosys toolchain, and the standalone checksum manifest is absent. Migration acceptance is therefore **PASS with documented environment deviations**.
