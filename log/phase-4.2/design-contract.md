# Phase 4.2 legal parameter contract (pcm_vad)

## Width contract (derived, no independent override)

- `SAMPLE_W = 16` (fixed by port and fixed-point spec)
- `SQ_W = 2*SAMPLE_W - 1 = 31`
- `ENERGY_W` is a **localparam** derived as `SQ_W` (31); the independent override parameter is removed (F8).
- `SHIFT = $clog2(FRAME_LEN)`
- `ACC_W = SQ_W + SHIFT` (39 for FL=256)
- `IDX_W = SHIFT`
- `ON_CNT_W = $clog2(ONSET_FRAMES + 1)`
- `OFF_CNT_W = $clog2(OFFSET_FRAMES + 1)`
- `ENERGY_MAX = (1 << ENERGY_W) - 1 = 2^31 - 1 = 2147483647`
- Actual frame energy maximum is `2^30 = 1073741824`, so thresholds up to `2^31-1` are representable and legal.

## Legal parameter domain

| Parameter | Constraint | Rationale |
|---|---|---|
| `FRAME_LEN` | >= 2 and power of two | `$clog2(1)=0` is illegal; power of two keeps `>> SHIFT` an exact average (F1) |
| `SAMPLE_W` | == 16 | fixed-point spec, `SQ_W=31`, `ACC_W` bound |
| `ONSET_THRESH` | 0 .. `ENERGY_MAX` (2^31-1) | no truncation when sliced to `ENERGY_W` (F2) |
| `OFFSET_THRESH` | 0 .. `ONSET_THRESH` | hysteresis ordering; equality legal and tested (F3) |
| `ONSET_FRAMES` | >= 1 | confirmation counter terminal value `N-1` must be non-negative |
| `OFFSET_FRAMES` | >= 1 | same |
| `ENERGY_W` | not a parameter; derived 31 | removes independent inconsistent override (F8) |
| `$clog2` widths | derived from legal parameters above | `IDX_W >= 1`, `ON_CNT_W >= 1`, `OFF_CNT_W >= 1` |

## Equality semantics

`OFFSET_THRESH == ONSET_THRESH` is legal: onset uses `>=` and offset uses `<`, so equality removes the hysteresis band while remaining deterministic. This matches `docs/interfaces.md` and the existing Python model.

## Portable elaboration/simulation checks

Verilator, Icarus, and Yosys disagree on `$error`/`$fatal` support and on format arguments in `$error`:

- Verilator elaborates `$error` in a generate branch and exits 1 with `USERERROR`.
- Yosys elaborates `$error` in a generate branch and exits 1 with `ERROR:` (literal `%0d`, no format expansion).
- Icarus does not execute generate-branch `$error` at compile or run time; it executes an `initial` block with `$fatal(1, "...")` and exits 1.
- Verilator and Yosys reject `$fatal` in elaboration; therefore `$fatal` is guarded by `` `ifndef SYNTHESIS `` (Verilator defines SYNTHESIS; Yosys does not compile the guarded block for synthesis, though it still parses it in `read_verilog` — verified in probe 16 and probe 22 where Yosys reported the `$error` first and never reached `$fatal`).

Therefore each invalid parameter class uses an explicit constant message token `CHECKFAIL_<CLASS>` emitted by:
1. a generate-branch `$error("CHECKFAIL_<CLASS>")` (Verilator + Yosys), and
2. an `` `ifndef SYNTHESIS `` initial `$display("CHECKFAIL_<CLASS>"); $fatal(1, " ");` (Icarus).

The generate branch is closed with a safe dummy assignment so Verilator/Yosys parse the invalid configuration without unrelated syntax errors. The tokens are distinct per class so negative tests verify rejection for the intended reason. Verilator `-Wall` is clean on all legal configurations because the `PARAM_OK` generate branch keeps the real datapath selected and no invalid-range declarations remain.
