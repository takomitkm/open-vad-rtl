# Local Migration Review

## Reproduced cloud behavior

- RTL, model, testbenches, formal harnesses, tests, scripts, research documents, cloud logs, and review bundle were restored intact.
- Verilator lint: 0 warnings/errors.
- Icarus baseline TB: PASS (frames=7, starts=1, ends=1, errors=0).
- Icarus directed edge TB: PASS (9 cases, errors=0).
- Independent Python model self-check: expected energy 1000000 and frame_valid True.
- Cocotb: 7 modules, 0 failures, in both valid full regression runs.
- Bounded formal: `vad_formal` PASSED; `vad_formal_bad` negative control FAILED; wrapper exit 0 after the documented Yosys 0.52 compatibility adjustment.
- Yosys synthesis: completes with 0 warnings, 0 memories, 87 flip-flops.
- No RTL, model, testbench, formal harness, or test content was modified.

## Local-only failures and resolutions

1. **Cocotb libpython failure** (first `run-tests.sh`): the source-built Python 3.12 initially had only a static libpython. Rebuilt Python with `--enable-shared`; cocotb then found `/home/takomi/workspace/_openvad_mig/python312/lib/libpython3.12.so.1.0`.
2. **Formal negative-control false PASS** (first `run-formal.sh`): Yosys 0.52 did not export edge-triggered `$check` cells into SMT2 metadata; all assertions were effectively `true`. Added `async2sync; chformal -lower` to the SMT2 generation command in `scripts/run-formal.sh`. Verified assertion metadata is emitted (8 asserts in positive harness, 1 in negative control) and the negative control fails as designed.
3. **Archive manifest absent**: no `open-vad-rtl-cloud-handoff.sha256` file was delivered. The computed archive SHA-256 matches the value recorded in `cloud-handoff.md` section 9; independent manifest verification is explicitly marked unavailable.

## Environment differences

| Item | Cloud | Local |
|---|---|---|
| Ubuntu | 24.04.5 LTS | 26.04 LTS |
| Python | 3.12.3 | 3.12.11 (source-built) |
| Verilator | 5.020 | 5.032 |
| Icarus | 12.0 | 12.0 |
| Yosys / abc | 0.33 | 0.52 |
| Z3 | 4.8.12 | 4.13.3 |
| SymbiYosys | not installed | not installed |
| Generic cells | 2129 | 2135 |
| Wires | 2029 | 2035 |
| Memories / FFs / warnings | 0 / 87 / 0 | 0 / 87 / 0 |

The cell/wire delta is +6 with unchanged FF count and unchanged RTL. It is attributed to Yosys version differences, not to a source change.

## Phase 3.1 findings review (no fixes applied)

- **F1 — FRAME_LEN legal domain**: `FRAME_LEN=1` makes `$clog2(1)=0` and creates zero-width/negative-range hazards. `docs/interfaces.md` requires power-of-two `FRAME_LEN >= 2`. A future elaboration-time guard could use a generate-if with `$error` or a localparam assertion pattern, but this phase did not modify RTL.
- **F2 — threshold width validation**: thresholds ≥ 2^31 are truncated at `rtl/pcm_vad.sv:43-44`. The documented legal domain is `0..2^31-1`. A future elaboration-time `$error` guard should compare the parameter against `32'h7fffffff` or `(1 << ENERGY_W) - 1` before vector slicing.
- **F3 — hysteresis ordering**: `OFFSET_THRESH > ONSET_THRESH` is not checked by RTL even though the Python model rejects it. A future elaboration-time `$error` guard should reject the reversed ordering.
- **F4 — default parameter formal proof**: not attempted locally. The cloud review already recorded that FRAME_LEN=256 deep proof was incomplete and the FL=64 harness had alignment issues. No long-running proof was repeated.
- **F5 — remaining coverage**: all cloud-added coverage was preserved: `tb/pcm_vad_edge_tb.sv` (9 directed cases) and cocotb modules `test_boundaries_one.py`, `test_boundaries_wide.py`; all ran locally.
- **F6 — model domain**: Python model remains more permissive than RTL (`frame_len=1`, unbounded integers). Retained as a documented concern.
- **F7 — X propagation**: no systematic X/unknown propagation check was added. Retained as a documented concern.
- **F8 — ENERGY_W**: overridable parameter remains not enforced against `SQ_W+SHIFT`. Retained as a documented concern.

## Remaining engineering issues

- Standalone SHA-256 manifest absent from the delivery directory; future handoffs should include and verify it.
- Local toolchain versions differ from the cloud baseline. Exact cell-count equality is not achievable without pinning Yosys 0.33; this was not pursued.
- Yosys 0.52 requires the formal assertion-export adjustment; future script cleanup may add a version-detected branch instead of an unconditional compatibility step.
- F1–F3 and F6–F8 remain unresolved by design; no RTL changes were made in this phase.
- Default FRAME_LEN=256 deep formal proof remains incomplete.
- README remains Phase 0-era text; `docs/project-status.md` is the authoritative status document.

## Recommended next tasks

1. Human review of this migration report and acceptance decision.
2. Decide whether to pin Yosys 0.33 for exact cell-count reproduction or accept 0.52 semantics with a documented baseline.
3. Add elaboration-time parameter checks for F1–F3 in a separate phase with red/green tests.
4. Improve the formal harnesses so Yosys 0.52 exports assertions natively without the compatibility step, and revisit F4 with bounded, efficient properties.
5. Establish the first public source commit only after user approval; configure Git identity explicitly at that time.

## Stop condition

This phase stopped after environment reconstruction, baseline reproduction, and migration review. No PDM/filterbank/Goertzel/noise-estimation/audio-buffering/advanced-classification/ASIC-physical-design work was started. No commit, push, PR, merge, or default-branch change was performed.
