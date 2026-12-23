# Phase 10A — SKY130A Smoke Test (LibreLane)

Date: 2026-12-23. Both the official LibreLane `--smoke-test` and the official `spm` example were
run through the full Classic flow with SKY130A (`sky130_fd_sc_hd`).

## Official smoke test

Command (inside LibreLane `nix-shell`):

```bash
librelane --log-level INFO --condensed --show-progress-bar --smoke-test
```

Result: **Smoke test passed**, exit 0 (log: `log/phase-10a/sky130-smoke.log`). The flow reached
stage 80/80, including Magic DRC, KLayout DRC, Netgen LVS, and routing DRC checks clear.

## Persistent spm example (evidence retained)

The official `spm` example was copied to `~/workspace/_openvad_mig/sky130-smoke/spm` and run
with `librelane config.yaml` (log: `log/phase-10a/spm-run.log`; run dir:
`~/workspace/_openvad_mig/sky130-smoke/spm/runs/RUN_2026-12-23_11-06-30`).

### Flow stages completed

Verilator lint → Yosys synthesis → floorplan → placement → CTS → global routing → detailed
routing → RCX/STA → Magic DRC → KLayout DRC → Netgen LVS → manufacturability report.
`Flow complete`, exit 0.

### Synthesis and physical metrics (from `final/metrics.json`)

| Metric | Value |
|---|---:|
| Synthesis cells (Yosys, sky130_fd_sc_hd) | 222 |
| Synthesis area | 3294.41 µm² |
| Final instance count (incl. fill/tap/buffers) | 1226 |
| Standard-cell instances | 423 |
| Sequential cells | 64 |
| Core area | 7214.42 µm² |
| Die area | 10367.1 µm² |
| Utilization | 0.630 |
| Setup WNS / TNS | 0 / 0 |
| Setup worst slack (ss corner) | +3.59 ns |
| Hold WNS / TNS | 0 / 0 |
| Hold worst slack | +0.253 ns |
| Magic DRC errors | 0 |
| KLayout DRC errors | 0 |
| Routing DRC errors | 0 |
| LVS errors / unmatched nets / devices | 0 / 0 / 0 |
| Antenna violations | 0 |
| Routed wirelength | 6508 |
| Global route wirelength | 10695 |
| Tool-reported total power | 0.001484736 (as reported by LibreLane metrics) |

Warnings observed (benign, retained in log): duplicate liberty library load warnings
(STA-1140), LEF58_ENCLOSURE warnings for some layers, `VSRC_LOC_FILES` not set (IR drop
accuracy note), floating nets warning in post-GPL repair. No DRC/LVS/antenna violations.

## Honest limitations

- This is an open PDK "Experimental Preview" flow; passing this flow is not foundry sign-off
  and not a tapeout qualification.
- No pad ring / package / analog / ESD / IO cells are included; core-only implementation.
- Power is a tool-reported estimate without a specified activity file; not a silicon claim.
- No post-layout gate-level simulation or formal equivalence was run in this smoke test.
