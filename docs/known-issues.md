# Known Issues

## Carried from Phase 3.1 (updated by Phase 4.2)

| ID | Status | Notes |
|---|---|---|
| F1 | **FIXED (4.2)** | `FRAME_LEN` must be power of two >= 2; rejected at elaboration/simulation with `CHECKFAIL_FRAME_LEN` in Verilator, Icarus, Yosys |
| F2 | **FIXED (4.2)** | `ONSET_THRESH` range-checked against `2^31-1` before slicing (`CHECKFAIL_ONSET_THRESH`) |
| F3 | **FIXED (4.2)** | `OFFSET_THRESH <= ONSET_THRESH` enforced (`CHECKFAIL_HYSTERESIS`); equality legal and tested |
| F4 | OPEN | Default FRAME_LEN=256 deep formal proof incomplete; FL=64 harness alignment issue unresolved. Do not claim default-parameter formal proof. |
| F5 | CLOSED (3.1) | Directed edge TB + wide/one cocotb modules preserved and passing |
| F6 | **FIXED (4.2)** | Python model now enforces the same domain as RTL (frame_len >= 2, sample_width 16, thresholds bounded) |
| F7 | PARTIAL | 3 directed Icarus X-propagation checks added (scripts/check-xprop.py); systematic formal X check still absent |
| F8 | **FIXED (4.2)** | `ENERGY_W` demoted to derived localparam; no independent override |

## Local toolchain notes

- Yosys 0.52 does not export edge-triggered `$check` cells to SMT2 directly;
  `scripts/run-formal.sh` inserts `async2sync; chformal -lower` (documented compatibility step).
- Yosys `chparam` chained invocations leave derived localparams stale; parameter tests use a
  single `chparam -set ... -set ...` call per configuration.
- Ubuntu 26.04 apt has no Python 3.12; a shared-libpython 3.12.11 is source-built at
  `~/workspace/_openvad_mig/python312` (outside the repo). cocotb requires
  `LD_LIBRARY_PATH` to include that lib dir.
- Yosys cell count on 0.52 is 2135/2148 (4.1/4.2) vs cloud 2129 (0.33); FFs/warnings/memories
  identical. Not a defect; version difference documented in Phase 4.1/4.2 reports.

## Phase 5 notes

- DEMAND (noise dataset) could not be machine-verified this run (Zenodo API HTTP 403); it was
  not used. MUSAN + LibriSpeech cover the baseline needs under CC BY 4.0.
- LibriSpeech ground truth uses an RMS floor approximation (no word timestamps) — documented
  in docs/evaluation-protocol.md.

## Phase 7 notes

- Advanced RTL `pcm_vad_adv` adds ~1557 generic cells / 74 FFs over baseline (3705 vs 2148
  cells; 161 vs 87 FFs) on local Yosys 0.52, dominated by the 39-bit EMA gate. No memories,
  no new multipliers.
- Advanced formal harness has only a positive bounded proof (no negative control yet).
- Real-audio RTL simulation is limited to a 4-recording × 120-frame subset; full-corpus RTL
  simulation was not run.
- MUSAN noise subset still not extracted (archive download in progress); Phase 5/6/7 evaluation
  non-speech is MUSAN music only.
