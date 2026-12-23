# Phase 10B — Timing Analysis

Date: 2026-12-23. All numbers are from the pinned LibreLane 3.0.19 + SKY130A
(`sky130_fd_sc_hd`, PDK revision `8afc8346a57fe1ab7934ba5a6056ea8b43078e71`) flow.
Clock period is varied by `CLOCK_PERIOD` override; all other settings are identical
(`FP_CORE_UTIL=50`, `IO_DELAY_CONSTRAINT=20` → input/output delay 20% of period,
`CLOCK_UNCERTAINTY_CONSTRAINT=0.25 ns`, `CLOCK_TRANSITION_CONSTRAINT=0.15 ns`).

## Baseline PCM VAD (`rtl/pcm_vad.sv`)

### 20 ns scenario (Phase 10A run, reproduced identically in 10B run)

- Operating corner for worst setup: **max_ss_100C_1v60**.
- Worst setup slack: **−1.854614 ns** (VIOLATED); total negative slack **−18.961254 ns**;
  **56 violating endpoints** overall (21 in max_ss corner, 19 in nom_ss, 16 in min_ss).
- Worst path: **Startpoint `pcm_sample[6]` (input port)** → **Endpoint `_3521_` FF**
  (Q = `u_vad.quiet_cnt[2]`).
  - Data arrival time 22.185621 ns; data required time 20.331007 ns.
  - 43 net segments / 84 cell instances along the path; dominant cell types:
    `xor2_2` (10), `xnor2_2` (8), `buf_6` (6), `xnor2_4` (6), plus `a211oi_2`/`a311o_2`/`a41o_4`
    and input buffers.
  - Path composition: input buffers → 16×16 squarer (XOR/XNOR array) → 39-bit accumulator
    adder → energy threshold comparison → FSM confirmation counters
    (`quiet_cnt[2:0]`, `onset_cnt[1:0]`, state-related FFs) and accumulator high bits
    (`acc[31..38]`).
  - Input external delay 4.0 ns (20% of 20 ns); clock uncertainty 0.25 ns; library setup
    0.1446 ns; clock network delay propagated.
- Max slew violations: **121**; max fanout violations: 1; max capacitance violations: 0.
- Other corners: nom_tt_025C_1v80 setup slack +6.645 ns; nom_ff_n40C_1v95 +10.001 ns.
- Interpretation: the critical path is the single-cycle combinational chain
  **squarer → accumulator → comparator → FSM counter**, not frame-completion or high-fanout
  control alone (input fanout is also significant: 10-way buffered input). There is no
  pipeline register between the squarer, accumulator and compare/FSM logic.
- At 50 ns and 100 ns: **setup WNS 0, TNS 0, 0 violating endpoints**; hold clean; DRC/LVS 0.
- Observed closing period lies in (20, 50] ns; 50 ns is the tightest tested scenario that
  closes. (No interpolation claim is made beyond the measured scenarios.)

### Baseline scenario summary (all corners, slow corner worst)

| Clock period | Setup WNS | Setup TNS | Setup viol. | Hold WNS | Max slew viol. | DRC/LVS |
|---:|---:|---:|---:|---:|---:|---|
| 20 ns | −1.8546 | −18.9613 | 56 | 0 | 121 | 0 / 0 |
| 50 ns | 0 | 0 | 0 | 0 | 290 | 0 / 0 |
| 100 ns | 0 | 0 | 0 | 0 | 290 | 0 / 0 |
| 500 ns | 0.0000 | 0.0000 | 0 | 0.0000 | 290 | 0/0/0 |
| 488 ns | 0.0000 | 0.0000 | 0 | 0.0000 | 290 | 0/0/0 |

## Advanced PCM VAD (`rtl/pcm_vad_adv.sv`)

### 20 ns scenario (advanced, run 12-59-05)

- Worst setup corner: **max_ss_100C_1v60**; WNS **−16.3194 ns**, TNS **−239.7453 ns**,
  **155 violating endpoints** (46 in max_ss corner).
- Worst path: **`pcm_sample[13]` → `_5844_` FF** (Q = `u_vad.g_impl.u_fsm.quiet_cnt[2]`);
  73 net segments along the path (vs 43 for baseline); dominant cell types include `a21o_4`
  (16), `xnor2_2` (12), `xor2_2` (10), `buf_2`/`buf_6`, `nand2_2`, `o21a_4`, `a22o_4`.
- The path is the same architectural chain as baseline (squarer → accumulator → threshold
  compare → FSM quiet counter) with the additional **energy EMA + steady/music_like gate**
  logic in series; this is consistent with the longer net count (73 vs 43) and the added
  gate module being the only new combinational logic.
- Max slew violations: 330; max fanout violations: 1; max cap violations: 0.
- Corner slacks: max_ss −16.32 ns, nom_ss −16.07 ns, min_ss −15.81 ns, max_tt −1.03 ns,
  nom_tt −0.91 ns, min_tt −0.79 ns, ff corners +5.3/+5.4/+5.5 ns.
- LibreLane returned exit 2 at the deferred setup checker because setup violations also exist
  in tt corners; all flow steps (through DRC/LVS) completed and final metrics were written.
  DRC/LVS 0/0.

### 50 ns scenario (advanced, run 13-12-23)

- WNS **−2.2944 ns**, TNS **−12.5311 ns**, **23 violating endpoints** (8 in max_ss corner);
  worst path `pcm_sample[11]` → `u_vad.g_impl.u_fsm.quiet_cnt[1]`, 75 net segments.
- Corner slacks: max_ss −2.29 ns, nom_ss −1.83 ns, min_ss −1.38 ns; tt corners positive
  (+18.5/+18.8/+19.0 ns); ff +26.7/+26.9/+27.0 ns.
- Max slew violations: 501; max cap 0; max fanout 1; DRC/LVS 0/0; flow exit 0.

### 100 ns scenario (advanced, run 13-17-01)

- **Setup WNS 0, TNS 0, 0 violating endpoints**; hold clean; DRC/LVS 0/0; flow exit 0.
- Advanced closes at 100 ns (and slower); it does not close at 50 ns (or 20 ns).

### 500 ns and 488 ns scenarios (advanced)

- Both close with **setup WNS 0, TNS 0, 0 violating endpoints**; hold clean; DRC/LVS 0/0;
  flow exit 0. Max slew violations 585 (unchanged physical implementation across 100/500/488 ns).
- 488 ns is a conservative rounded bound for the 2.048 MHz PDM clock period (488.28125 ns);
  500 ns is tighter than the 1.024 MHz profile period (976.5625 ns). Both PDM profiles close.

### Advanced scenario summary

| Clock period | Setup WNS | Setup TNS | Setup viol. | Hold WNS | Max slew viol. | DRC/LVS |
|---:|---:|---:|---:|---:|---:|---|
| 20 ns | −16.3194 | −239.7453 | 155 | 0 | 330 | 0 / 0 |
| 50 ns | −2.2944 | −12.5311 | 23 | 0 | 501 | 0 / 0 |
| 100 ns | 0 | 0 | 0 | 0 | 585 | 0 / 0 |
| 500 ns | 0 | 0 | 0 | 0 | 585 | 0/0/0 |
| 488 ns | 0 | 0 | 0 | 0 | 585 | 0/0/0 |


## Timing architecture recommendation

- **Baseline** does not need 50 MHz: at 50 ns (20 MHz) and slower it closes with zero setup
  violations; 20 ns fails because the unpipelined squarer→accumulator→compare→FSM chain is
  ~22.2 ns in the slow corner (plus input delay/uncertainty). The throughput requirement is
  only 8 kHz (125 µs) / 16 kHz (62.5 µs) sample rate.
- **Advanced** adds the 39-bit energy EMA and steady/music_like gate; see its measured
  critical path below. It should close at PDM-clock periods (488.28 ns / 976.56 ns) without
  changes; pipelining is only required for a 50 MHz-class target.
- **Next most valuable RTL optimization (not implemented in 10B)**: register the squarer
  product (or accumulator result) before the threshold compare/FSM to break the longest
  combinational chain; optionally narrow the comparison to the active energy bits. This
  would be a Phase 10C decision.
- No RTL was modified in Phase 10B; all constraints files are preserved in the run
  directories (`final/sdc/*.sdc`, `resolved.json`).
