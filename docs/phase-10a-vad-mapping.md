# Phase 10A — Initial VAD Mapping Assessment (SKY130A / LibreLane)

Date: 2026-12-23. The Phase 3 baseline `rtl/pcm_vad.sv` was mapped through the same pinned
LibreLane/SKY130A flow used by the smoke test. **The RTL was not modified**; a pure port wrapper
`asic/sky130/pcm_vad/pcm_vad_top.sv` was added. Configuration:
`asic/sky130/pcm_vad/config.yaml` (`DESIGN_NAME: pcm_vad_top`, `CLOCK_PORT: clk`,
`CLOCK_PERIOD: 20` ns).

## Constraints and assumptions

- **Clock period 20 ns (50 MHz)**: this is a documented assessment assumption for a portable
  digital core, not a product requirement and not tuned to force a pass.
- Reset: synchronous active-low `rst_n` from `pcm_vad` (not a separate reset tree).
- IO: parallel digital core ports only — `clk`, `rst_n`, `sample_valid`, `pcm_sample[15:0]`,
  `frame_valid`, `frame_energy[30:0]`, `speech_active`, `speech_start`, `speech_end`
  (54 IO bits). No pad ring, no analog, no SRAM, no PDM frontend in this mapping run.
- PDK/tool revisions: see `analysis/asic/pinned-manifest.json`.

## Flow result (LibreLane Classic, SKY130A `sky130_fd_sc_hd`)

Flow completed exit 0, log `log/phase-10a/vad-run.log`, run directory
`asic/sky130/pcm_vad/runs/RUN_2026-12-23_11-08-11`.

| Metric | Value |
|---|---:|
| Yosys synthesis cells (mapped) | 1844 |
| Synthesis area | 19090.81 µm² |
| Synthesis sequential cells | 87 (`sky130_fd_sc_hd__dfxtp_2`) |
| Final instance count (incl. fill/tap) | 7023 |
| Standard-cell instances | 2721 |
| Sequential cells | 87 |
| Clock buffers / timing-repair buffers | 26 / 303 |
| Core area | 37666.1 µm² |
| Die area | 44830.5 µm² |
| Utilization | 0.6277 |
| Setup WNS / TNS | **−1.8546 ns / −18.9613 ns** |
| Setup violations | **56 endpoints** |
| Hold WNS / TNS | 0 / 0 (worst hold slack +0.1046 ns) |
| Magic DRC errors | 0 |
| KLayout DRC errors | 0 |
| Routing DRC errors | 0 |
| LVS errors / unmatched nets / devices | 0 / 0 / 0 |
| Antenna violations | 0 |
| Routed / global wirelength | 47958 / 78342 |
| Tool-reported total power | 0.009665 (as reported by LibreLane metrics) |

Worst setup slack is at the slow corner (`ss_100C_1v60`, −1.85 ns); typical/ff corners show
positive slack. Timing repair inserted 303 buffers/26 clock buffers but could not close 20 ns.

## Interpretation (honest)

- **At the 20 ns assessment target, the baseline PCM VAD does not meet setup timing**
  (−1.85 ns WNS, 56 violating endpoints). This is a real mapping result, not forced to pass.
- The flow itself completed: synthesis, floorplan, placement, CTS, global/detailed routing,
  RCX/STA, Magic/KLayout DRC, Netgen LVS, and manufacturability report. DRC/LVS/antenna are
  clean in this tool/deck scope.
- The design is small (1844 mapped cells, 87 FFs) and core-only; no pad ring, analog, ESD,
  package, or tapeout readiness is claimed. This is an initial mapping assessment only.
- If a 50 MHz target is required, the critical path (combinational squarer/accumulator/compare
  path) would need pipelining or a relaxed clock target; that is an RTL/architecture decision
  for a later phase and was not done here. At the PDM bit-clock rate (2.048 MHz, 488 ns period)
  the assessment target is far more relaxed, but no claim is made without a separate run.

## Artifacts

- Config/wrapper: `asic/sky130/pcm_vad/config.yaml`, `asic/sky130/pcm_vad/pcm_vad_top.sv`
- Logs: `log/phase-10a/vad-run.log`, `log/phase-10a/vad-yosys-synthesis.log`
- Metrics: `log/phase-10a/vad-metrics.json`, `log/phase-10a/vad-metrics.csv`
- Run directory (GDS/DEF/SPEF/SPICE/SDF/LEF/LIB): `asic/sky130/pcm_vad/runs/RUN_2026-12-23_11-08-11/final/`

## Reproduce

```bash
. /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
cd ~/workspace/open-vad-rtl/asic/sky130/pcm_vad
nix-shell ~/workspace/_openvad_mig/librelane/shell.nix --run "librelane --log-level INFO --condensed config.yaml"
```
