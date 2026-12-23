# Phase 10B — PPA Comparison (Baseline vs Advanced VAD)

Date: 2026-12-23. Both designs mapped with the identical pinned flow: LibreLane 3.0.19,
SKY130A (`sky130_fd_sc_hd`, PDK revision `8afc8346a57fe1ab7934ba5a6056ea8b43078e71`),
`FP_CORE_UTIL=50`, same IO assumptions, same synthesis settings, same flow steps.
The only constraint difference across the timing-scenario table is `CLOCK_PERIOD`.

## Wrappers and configurations

- Baseline: `asic/sky130/pcm_vad_ts/pcm_vad_top.sv` (pure port wrapper around `rtl/pcm_vad.sv`),
  config `asic/sky130/pcm_vad_ts/config.yaml`. Phase 10A run `asic/sky130/pcm_vad/runs/RUN_2026-12-23_11-08-11`
  preserved; 10B baseline-20 run reproduced identical metrics.
- Advanced: `asic/sky130/pcm_vad_adv/pcm_vad_adv_top.sv` (pure port wrapper around
  `rtl/pcm_vad_adv.sv`, frozen Phase 6 params: ZCR_MAX=122, EMA_SHIFT=6, MOD_SHIFT=3,
  onset=1,000,000, offset=250,000, 3/5 confirmation), config `asic/sky130/pcm_vad_adv/config.yaml`.
- Unavoidable difference: advanced wrapper exposes `frame_zcr[7:0]` (8 extra output bits);
  no functional or flow-setting differences.
- Product candidate status: Phase 6 selected the advanced candidate; Phase 10A mapped only
  the baseline, so this report characterizes both. The advanced VAD is not declared final solely
  from the music-only benchmark; full-MUSAN results are in `docs/phase-10b-dataset-addendum.md`.

## PPA at 20 ns (50 MHz) — same constraints

| Metric | Baseline | Advanced |
|---|---:|---:|
| Mapped standard cells (Yosys synthesis) | 1844 | 3040 |
| Sequential cells | 87 | 161 |
| Combinational cells (mapped − seq) | 1757 | 2879 |
| Synthesis area (µm²) | 19090.8096 | 30773.2640 |
| Final standard-cell instances | 2721 | 4491 |
| Core area (µm²) | 37666.1000 | 61370.1000 |
| Die area (µm²) | 44830.5000 | 69923.6000 |
| Utilization | 0.6277 | 0.6333 |
| Signal wirelength (routed) | 47958 | 81108 |
| Setup WNS (ns, ss corner) | -1.8546 | -16.3194 |
| Setup TNS (ns) | -18.9613 | -239.7453 |
| Setup violating endpoints | 56 | 155 |
| Hold WNS (ns) | 0.0000 | 0.0000 |
| DRC violations (magic+klayout+route) | 0 | 0 |
| LVS mismatches (errors+unmatched) | 0 | 0 |
| Estimated power (tool-reported) | 0.009665 | 0.046333 |

Additional area (advanced vs baseline at 20 ns): synthesis area +11682.45 µm² (61.2% increase); final stdcell instances 4491 vs 2721 (+1770); sequential 161 vs 87.

Note: the 20 ns advanced run completed through all flow steps and wrote final metrics, but
LibreLane returned exit 2 at the deferred setup checker because setup violations also appear
in tt corners (max_tt_025C_1v80 −1.03 ns); baseline 20 ns had violations only in ss corners and
exited 0. Metrics above are from the final artifacts; this is reported honestly.

## Timing sensitivity (slow corner max_ss_100C_1v60 for WNS/TNS)

| Clock period (ns) | Design | Setup WNS (ns) | Setup TNS (ns) | Setup viol. | Hold WNS (ns) | Max slew viol. | DRC/LVS |
|---:|---|---:|---:|---:|---:|---:|---|
| 20 | baseline | -1.8546 | -18.9613 | 56 | 0.0000 | 121 | 0/0/0 |
| 20 | advanced | -16.3194 | -239.7453 | 155 | 0.0000 | 330 | 0/0/0 |
| 50 | baseline | 0.0000 | 0.0000 | 0 | 0.0000 | 290 | 0/0/0 |
| 50 | advanced | -2.2944 | -12.5311 | 23 | 0.0000 | 501 | 0/0/0 |
| 100 | baseline | 0.0000 | 0.0000 | 0 | 0.0000 | 290 | 0/0/0 |
| 100 | advanced | 0.0000 | 0.0000 | 0 | 0.0000 | 585 | 0/0/0 |
| 500 | baseline | 0.0000 | 0.0000 | 0 | 0.0000 | 290 | 0/0/0 |
| 500 | advanced | 0.0000 | 0.0000 | 0 | 0.0000 | 585 | 0/0/0 |
| 488 | baseline | 0.0000 | 0.0000 | 0 | 0.0000 | 290 | 0/0/0 |
| 488 | advanced | 0.0000 | 0.0000 | 0 | 0.0000 | 585 | 0/0/0 |

Notes: 488 ns is a rounded, slightly tighter bound for the 2.048 MHz PDM clock period (488.28125 ns);
500 ns is tighter than the 1.024 MHz profile period (976.5625 ns). Power scales with clock
frequency (dynamic component); all values are tool estimates, not silicon measurements.
Generic Yosys cell counts are not ASIC area; ASIC area is the mapped synthesis/final area above.
