# Phase 10B.1 — Power Estimate Assumptions Audit (Part D)

Date: 2026-12-23. Audit of how LibreLane/OpenROAD produced the reported power values for the
baseline and advanced VAD. No RTL, flow setting, or constraint was changed.

## What was inspected

- `asic/sky130/pcm_vad_adv/runs/RUN_2026-12-23_13-24-26/55-openroad-stapostpnr/<corner>/power.rpt`
- `asic/sky130/pcm_vad_ts/runs/RUN_2026-12-23_13-08-09/.../power.rpt`
- `resolved.json` power-related keys, and searches for activity artifacts.

## Findings

1. **Units.** `report_power` header is explicit: `Power (Watts)`. The committed `power__total`
   metric is in **watts**. Baseline-488 total `0.000365` ≈ 0.37 mW; advanced-488 `0.001626` ≈
   1.63 mW; advanced-20 ns `0.04633` ≈ 46 mW. (Earlier PPA tables wrote raw metric values; the
   unit is watts.)

2. **Clock frequency used.** Each corner's `report_power` runs at that run's `CLOCK_PERIOD`
   (baseline-488 = 488 ns ≈ 2.048 MHz, advanced-488 = same). Confirmed by power scaling:
   advanced total power tracks period —
   - advanced: 20 ns → 0.0463 W, 50 ns → 0.01597 W, 100 ns → 0.00793 W, 488 ns → 0.00163 W.
     Roughly ∝ frequency (dynamic-dominated), as expected for P≈α·C·V²·f.

3. **Switching-activity assumptions — NO measured activity was supplied.**
   - No `.saif` / `.vcd` files exist under any run directory (search returned empty).
   - `resolved.json` has no `POWER_INPUT`/`SAIF`/`VCD`/`TOGGLE`/activity key; only power-pin
     definitions (`SCL_POWER_PINS=['VPWR','VPB']`, `VERILOG_POWER_DEFINE=USE_POWER_PINS`).
   - Therefore OpenROAD/OpenSTA used its **default toggle/activity model** (OpenSTA default
     clock toggle rate 0.5 and default input/cell switching activity), *not* stimulus-derived
     switching. The `power.rpt` contains no `set_power_activity`/SAIF line.
   - Breakdown shows Combinational ≈97–99%, Clock ≈1.6%, Sequential ≈1% — the signature of a
     generic default-activity estimate on a combinational-heavy datapath, not a realistic
     audio-stream duty cycle.

4. **Internal vs switching included.** Yes — `power.rpt` reports Internal, Switching, and
   Leakage groups separately and `power__total = internal + switching + leakage`. E.g.
   advanced-488 max_ss corner: internal 5.53e-4, switching 5.78e-4, leakage 2.0e-5, total 1.15e-3 W.
   (Nominal-corner metric `power__total` corresponds to the default reported corner.)

5. **Comparability between architectures.** Both designs used identical flow, corner set, clock
   period per scenario, and the same (default) activity model, so **relative** baseline-vs-advanced
   power at equal clock period is a fair comparison (advanced ~2.1× baseline at 488 ns, mostly
   from ~1.65× cells + extra EMA datapath). They are NOT comparable to real product power because
   absolute activity is assumed.

## Conclusion / classification

- These are **relative tool estimates under OpenSTA default switching activity at a specified
  clock period**, on SKY130A `sky130_fd_sc_hd`.
- They are **NOT measured silicon power** and **not** representative of a real audio workload
  (no VAD-specific duty cycle, no real input SAIF/VCD, no IO/pad/analog, no back-annotation of
  realistic clock-gating which this design does not use).
- Absolute mW figures should not be quoted as product power. For defensible numbers a Phase 10C
  task must supply representative activity: apply the real `pcm_valid`/sample duty cycle
  (1 sample per 62.5 µs at 16 kHz → the VAD is idle ~99.8% of cycles) and either a `.saif`/
  `.vcd` from RTL simulation of a representative audio stream, or an explicit
  `set_power_activity -clock/-input` reflecting the low audio activity rate.

## Recommended (not applied) corrections for Phase 10C

1. Generate VCD/SAIF from the cocotb/iverilog advanced-VAD simulation over a real utterance and
   feed `POWER_INPUT`/`VCD_FILE` to OpenROAD report_power for activity-accurate numbers.
2. If keeping default activity, report power only as a ratio (advanced/baseline) and label all
   absolute values "default-activity tool estimate."
3. Note that the design is deeply idle-duty-cycle (one frame per 256 samples), so realistic
   dynamic power is expected to be far below these default-activity figures.

## Reproduce

```bash
grep -A12 "report_power" \
  asic/sky130/pcm_vad_adv/runs/RUN_2026-12-23_13-24-26/55-openroad-stapostpnr/max_ss_100C_1v60/power.rpt
find asic/sky130/pcm_vad_adv/runs -iname '*.saif' -o -iname '*.vcd'   # empty -> default activity
```
