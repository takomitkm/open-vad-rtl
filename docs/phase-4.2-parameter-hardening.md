# Phase 4.2 — Parameter Safety and Verification Hardening

## Objective and result

Resolved F1–F3 and the related width/domain inconsistencies F6/F8 without changing default-parameter behavior. The Python golden model and the RTL now enforce the same legal parameter domain. All acceptance checks pass.

## Legal parameter contract

One contract governs RTL, model, and tests (also captured in `log/phase-4.2/design-contract.md`):

| Parameter / quantity | Legal domain | Notes |
|---|---|---|
| `FRAME_LEN` | power of two, >= 2 | `$clog2(1)=0` rejected (F1); power of two keeps `>> SHIFT` exact |
| `SAMPLE_W` | exactly 16 | fixed by the 16-bit PCM / fixed-point spec |
| `ENERGY_W` | derived `2*SAMPLE_W-1 = 31`, not a parameter | removes independent inconsistent override (F8) |
| `ONSET_THRESH` | 0 .. `2^31-1` (2147483647) | range-checked before slicing; no silent truncation (F2) |
| `OFFSET_THRESH` | 0 .. `ONSET_THRESH` | hysteresis ordering enforced; equality legal (F3) |
| `ONSET_FRAMES`, `OFFSET_FRAMES` | >= 1 | avoids zero-width `$clog2(N+1)-1` counters |
| `SHIFT`, `IDX_W`, `ON_CNT_W`, `OFF_CNT_W`, `ACC_W`, `SQ_W` | derived from legal parameters | widths clamped to >= 1 only on the illegal diagnostic path |

Equality `OFFSET_THRESH == ONSET_THRESH` is legal: onset uses `>=` and offset uses `<`, so equality removes the hysteresis band deterministically. This matches `docs/interfaces.md` and the existing Python model.

## RTL changes

`rtl/pcm_vad.sv`:

- Removed the independent `ENERGY_W` override parameter; `frame_energy` uses the derived `[2*SAMPLE_W-2:0]` width (31 bits).
- Added explicit `localparam` validity flags (`FRAME_LEN_OK`, `SAMPLE_W_OK`, `ONSET_OK`, `OFFSET_OK`, `ON_CNT_OK`, `OFF_CNT_OK`, `PARAMS_OK`) and `ENERGY_MAX = (1 << ENERGY_W) - 1`.
- Clamped derived widths (`IDX_W`, `ON_CNT_W`, `OFF_CNT_W`) to >= 1 when parameters are illegal so the diagnostic path is reached without unrelated zero/negative range errors.
- Added a portable dual diagnostic per invalid class with unique constant tokens:
  - `` `ifndef SYNTHESIS `` initial `$display("CHECKFAIL_<CLASS>"); $fatal(1, " ");` for Icarus;
  - generate-branch `$error("CHECKFAIL_<CLASS>")` for Verilator and Yosys.
- Gated the datapath with `PARAMS_OK` while keeping `idx`, `acc`, `onset_cnt`, `quiet_cnt` at module scope so cocotb's existing internal-signal introspection continues to work.
- Added a narrow `/* verilator lint_off UNSIGNED */` waiver around the two threshold comparisons, needed only for legal constant thresholds 0 / `2^31-1`.

## Model changes

`model/pcm_vad_model.py`:

- Enforces `frame_len >= 2` and power-of-two (closed F6 mismatch).
- Enforces `sample_width == 16`, `onset_thresh` in `0..2^31-1`, `offset_thresh` in `0..onset_thresh`, and both confirmation counts >= 1.
- Uses the same `CHECKFAIL_<CLASS>` tokens in `ValueError` messages.

## Tool-portability findings

The three tools disagree on elaboration diagnostics:

| Tool | `$error` in generate | `$fatal` in initial | Observed |
|---|---|---|---|
| Verilator 5.032 | supported, exit 1 with `USERERROR` | ignored during lint-only | uses generate `$error` |
| Yosys 0.52 | supported, exit 1 with `ERROR:` | unsupported (`Can't resolve task name`) | uses generate `$error`; note `%0d` is not expanded by Yosys, so constant tokens are used |
| Icarus 12.0 | ignored at compile/run time | supported, exit 1 | uses guarded initial `$fatal` |

Yosys `chparam` re-evaluation is order-sensitive: multiple chained `chparam` commands can leave derived localparams stale. Legal/illegal Yosys parameter tests therefore use a single `chparam -set ... -set ... pcm_vad` invocation. This is a test-harness detail, not an RTL defect.

## Regression evidence

| Command | Exit | Evidence |
|---|---:|---|
| `bash scripts/check-tools.sh` | 0 | `log/phase-4.2/check-tools.out` |
| `bash scripts/run-tests.sh` (run 1) | 0 | `log/phase-4.2/run-tests-1.out` |
| `bash scripts/run-tests.sh` (run 2) | 0 | `log/phase-4.2/run-tests-2.out` |
| `bash scripts/run-formal.sh` | 0 | `log/phase-4.2/run-formal.out` (positive PASSED, negative FAILED) |
| `python3 scripts/test-parameters.py` | 0 | `log/phase-4.2/test-parameters.out` |
| `python3 scripts/check-xprop.py` | 0 | `log/phase-4.2/xprop-check.log` (`XPROP_RESULT=PASS checks=3 errors=0`) |
| Icarus edge TB | 0 | `log/phase-4.2/edge-tb.log` (`EDGE_RESULT=PASS frames=9 errors=0`) |
| Model self-check | 0 | `log/phase-4.2/model-selfcheck.log` |
| Default RTL vs Phase 4.1 baseline differential | 0 | `log/phase-4.2/equiv-default.log` (`EQUIV_RESULT=PASS cycles=20000 errors=0`) |

`test-parameters.py` covers 8 invalid classes × 3 tools (24 negative checks) and 7 legal boundary configurations × 3 tools (21 positive checks), plus 14 model checks. Each negative check asserts the expected `CHECKFAIL_<CLASS>` token and that the first error line carries that token (no unrelated syntax error).

Legal boundary cases: `FRAME_LEN=2`, `FRAME_LEN=256`, `FRAME_LEN=64`, `ONSET_THRESH=0/OFFSET_THRESH=0`, `ONSET_THRESH=2147483647/OFFSET_THRESH=0`, `ONSET_THRESH=2147483647/OFFSET_THRESH=2147483647`, `ONSET_FRAMES=1/OFFSET_FRAMES=1`.

## Synthesis statistics

| Metric | Phase 4.1 baseline (local Yosys 0.52) | Phase 4.2 | Cloud reference (Yosys 0.33) |
|---|---:|---:|---:|
| Generic cells | 2135 | 2148 | 2129 |
| Wires | 2048 | 2048 (baseline 2035) | 2029 |
| Memories | 0 | 0 | 0 |
| Flip-flops | 87 | 87 | 87 |
| Warnings | 0 | 0 | 0 |

The +13 cell / +13 wire delta on local Yosys 0.52 is explained by the `PARAMS_OK` guard on `frame_complete`, the two threshold-comparison wires, and constant-propagation differences; no flip-flops were added. The default-parameter functional equivalence check over 20000 randomized cycles with gaps confirms unchanged behavior.

## X/unknown checks

`scripts/check-xprop.py` generates an Icarus 4-state testbench using strict `===` / `!==` comparisons for reset with X inputs, invalid sample gaps with X data, and recovery after reset. It passes 3/3 checks. This is **not** formal X-propagation verification; driving valid X samples into the datapath is not guaranteed to resolve and remains outside scope.

## Remaining issues

- F4 (default FRAME_LEN=256 deep formal proof) remains incomplete; not attempted here.
- F7 (full systematic X-propagation) remains limited to the 3 directed simulation checks above.
- README remains Phase 0-era text; `docs/project-status.md` and this report are authoritative.

## Git discipline

No commit, push, PR, merge, reset, or clean was performed. Branch `cloud/eda-bootstrap` and all uncommitted work are preserved.
