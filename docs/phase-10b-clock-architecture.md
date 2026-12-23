# Phase 10B — Clock Architecture and Throughput Analysis

Date: 2026-12-23. This report answers the clock/interface questions for the PCM VAD
(baseline and advanced) and audits the PDM frontend clocking/CDC assumptions. No RTL was
modified and no ASIC configuration from Phase 10A was changed.

## 1. Actual throughput requirements

### PCM detector (both baseline and advanced)

- Target input: 8 kHz sample rate, 256 samples per frame, signed 16-bit mono.
- Frame period = 256 / 8000 = **32 ms**; one sample every **125 µs**.
- RTL handshake: `sample_valid` accepts at most one sample per `clk` cycle. Therefore the
  pure throughput lower bound is `f_clk >= 8 kHz` (**period >= 125,000 ns**). If the same
  detector consumes 16 kHz PCM from the PDM frontend, the bound is `f_clk >= 16 kHz`
  (**period >= 62,500 ns**).
- The timing-critical path is tens of ns (see `docs/phase-10b-timing-analysis.md`), so timing
  closure—not throughput—sets the minimum clock period. 50 MHz (20 ns) is **not** a product
  requirement; it was a Phase 10A evaluation assumption.

### PDM frontend

- Interface: external `pdm_clk` input; `pdm_data` sampled on rising edge; no generated clock.
- Default profile: `DECIM_RATIO=128`, `CIC_ORDER=3` → PCM rate = `pdm_clk / 128`.
  - **2.048 MHz** PDM clock (period **488.28125 ns**) → 16 kHz PCM.
  - **1.024 MHz** PDM clock (period **976.5625 ns**) with `DECIM_RATIO=64` → 16 kHz PCM.
  - (3.072 MHz → 325.520833 ns; 1.024 MHz/R=128 → 8 kHz PCM.)
- First valid PCM output after `(CIC_ORDER+1) * DECIM_RATIO` pdm_clk cycles (4th decimated
  output): at 2.048 MHz/R=128 = 512 cycles = **0.25 ms**; at 1.024 MHz/R=64 = 256 cycles =
  **0.25 ms**.
- These periods are far longer than the PCM VAD critical path; running the VAD in the
  `pdm_clk` domain is timing-safe by construction for the scenarios measured below.

## 2. Timing scenario results

Scenarios run with the same LibreLane 3.0.19 / SKY130A (revision `8afc8346…`) flow, same
`sky130_fd_sc_hd` library, same IO assumptions (`IO_DELAY_CONSTRAINT=20%` of period), same
`FP_CORE_UTIL=50`, same `SYNTH` settings; only `CLOCK_PERIOD` differs. 488 ns is a rounded
(conservative, slightly tighter) bound for the 2.048 MHz PDM clock period 488.28125 ns.
Full results: `analysis/asic/ppa-runs.csv`.

| Clock period | Design | Setup WNS (ns) | Setup TNS (ns) | Setup viol. | Hold WNS (ns) | Max slew viol. | DRC/LVS |
|---:|---|---:|---:|---:|---:|---:|---|
| 20 ns | baseline | -1.8546 | -18.9613 | 56 | 0.0000 | 121 | 0/0/0 |
| 20 ns | advanced | -16.3194 | -239.7453 | 155 | 0.0000 | 330 | 0/0/0 |
| 50 ns | baseline | 0.0000 | 0.0000 | 0 | 0.0000 | 290 | 0/0/0 |
| 50 ns | advanced | -2.2944 | -12.5311 | 23 | 0.0000 | 501 | 0/0/0 |
| 100 ns | baseline | 0.0000 | 0.0000 | 0 | 0.0000 | 290 | 0/0/0 |
| 100 ns | advanced | 0.0000 | 0.0000 | 0 | 0.0000 | 585 | 0/0/0 |
| 500 ns | baseline | 0.0000 | 0.0000 | 0 | 0.0000 | 290 | 0/0/0 |
| 500 ns | advanced | 0.0000 | 0.0000 | 0 | 0.0000 | 585 | 0/0/0 |
| 488 ns | baseline | 0.0000 | 0.0000 | 0 | 0.0000 | 290 | 0/0/0 |
| 488 ns | advanced | 0.0000 | 0.0000 | 0 | 0.0000 | 585 | 0/0/0 |

## 3. PDM frontend audit (read-only inspection of `rtl/pdm_frontend.sv`)

| Item | Finding |
|---|---|
| Clock interface | **External `pdm_clk` input**; module does not generate the microphone clock |
| Input sampling | `pdm_data` sampled on **rising edge** of `pdm_clk` (setup/hold per microphone datasheet) |
| CIC order | `CIC_ORDER` parameter, default **3** |
| Decimation ratio | `DECIM_RATIO` parameter, default **128**; must be power of two ≥ 32 |
| Accumulator width | `CIC_W = 2 + CIC_ORDER*log2(DECIM_RATIO)` = **23-bit signed** at default (range ±2^22−1); worst-case ±R^N = ±2^21 fits with margin |
| Output scaling | `SHIFT = CIC_ORDER*log2(R) − (PCM_W−1)` = **6** at default; arithmetic right shift, saturating to signed 16-bit |
| PCM output timing | `pcm_valid` one `pdm_clk` cycle every `DECIM_RATIO` cycles after startup; `pcm_sample` holds last value otherwise |
| Output valid semantics | First `CIC_ORDER` decimated outputs suppressed; valid from 4th output (out_count ≥ 3); reset clears `pcm_valid`/`pcm_sample` |
| Reset | Synchronous active-low `rst_n`; clears integrators, comb delays, counters, output |
| Overflow | No accumulator overflow for any 1-bit input stream (±2^21 max in 23-bit signed); only output saturation at 16-bit |
| Clock-domain assumptions | Single `pdm_clk` domain inside the module; no CDC logic inside |

**Standalone-ASIC gap**: a real PDM MEMS microphone requires a clock from the receiving
system. The current module only *receives* `pdm_clk`; a standalone ASIC needs a clock
generation path (e.g., divider from a system clock and an output pad) or must receive
`pdm_clk` from the host MCU. This is an integration/product decision; the frontend was not
redesigned in Phase 10B.

## 4. CDC assessment: can PDM frontend and PCM detector share one clock?

- **Yes, if the PCM VAD is clocked by the same `pdm_clk`**: connect `pdm_valid`/`pcm_sample`
  to the VAD `sample_valid`/`pcm_sample` directly. The VAD accepts one sample per
  `pcm_valid` pulse (every 128 pdm_clk cycles at R=128), so it has 127 idle cycles per
  sample; no CDC is required. This is the recommended first integration architecture.
- **No direct connection if the VAD runs on a different clock** (e.g., 50 MHz system clock):
  `pcm_valid` is a one-`pdm_clk`-cycle pulse; sampling it from another domain can miss or
  double-capture, and `pcm_sample` has no handshake. An explicit CDC (toggle synchronizer
  with held data, or async FIFO) would be required. The current interface does not provide
  one; do not integrate it with an undocumented asynchronous handshake.

## 5. Answers to the Phase 10B clock-architecture questions

1. **Which VAD implementation has the best area/latency trade-off?** Measured at 20 ns:
   baseline is smaller (1844 mapped cells / 19090.81 µm² synthesis area / 87 FFs) and closes
   at 50 ns; advanced is 3040 cells / 30773.26 µm² / 161 FFs and needs 100 ns. For pure
   area/latency the baseline wins. The advanced candidate is justified only where its
   false-alarm reduction is required (music-only FPR 0.9911 → 0.0784; noise-only FPR
   0.9617 → 0.5119 on the full-MUSAN test split), at the measured area/timing cost.
2. **How much additional area does advanced VAD require?** Synthesis area +11682.45 µm²
   (+61.2%); final standard-cell instances 4491 vs 2721 (+1770); sequential cells 161 vs 87
   (+74); core area 61370.1 vs 37666.1 µm² (+62.9%); die area 69923.6 vs 44830.5 µm² (+56.0%).
3. **Does the baseline actually need 50 MHz?** No. Its throughput requirement is 8 kHz
   (period 125,000 ns) for 8 kHz PCM or 16 kHz (62,500 ns) for 16 kHz PCM. Timing closes at
   50 ns (20 MHz) and at 100/500/488 ns with WNS 0; only the 20 ns (50 MHz) scenario fails
   (WNS −1.8546 ns). 50 MHz is not a product requirement.
4. **Does the advanced implementation need pipelining?** Only for a clock period below
   100 ns. It closes at 100 ns, 500 ns and 488 ns (WNS 0); it fails at 50 ns (WNS −2.2944 ns,
   23 violations) and 20 ns (WNS −16.3194 ns, 155 violations). At the PDM clock periods
   (488.28125 ns / 976.5625 ns) no pipelining is needed; a 50 MHz-class target would need a
   pipeline stage.
5. **What is the slowest defensible clock for each implementation?** Throughput sets the
   lowest frequency: 8 kHz (125 µs period) for 8 kHz PCM / 16 kHz (62.5 µs) for 16 kHz PCM.
   The fastest tested clock that closes timing is baseline 50 ns (20 MHz) and advanced 100 ns
   (10 MHz); 488 ns (2.048 MHz) and 500 ns (>1.024 MHz profile) close for both. Slowest
   PDM-derived product clock: 976.5625 ns (1.024 MHz profile, R=64).
6. **What are the actual integration clock requirements?** PCM VAD accepts one sample per
   `sample_valid` pulse (8 kHz or 16 kHz sample rate) and must be clocked fast enough to meet
   STA at the chosen period. PDM frontend: external `pdm_clk` = 2.048 MHz (period 488.28125 ns,
   R=128) or 1.024 MHz (period 976.5625 ns, R=64) for 16 kHz PCM; first valid PCM sample at
   4 decimated outputs = 0.25 ms after reset.
7. **Is a separate PDM clock domain necessary?** No, if the PCM VAD is clocked by the same
   `pdm_clk` (connect `pcm_valid`→`sample_valid`; 127 idle cycles per sample at R=128). If the
   VAD runs on a different clock, a separate domain exists and an explicit CDC (toggle
   synchronizer + held data or async FIFO) is required; the current RTL does not provide one.
8. **What is the next most valuable RTL optimization?** Pipeline the energy datapath:
   register the 16×16 squarer product (and/or the accumulator result) before the threshold
   compare/FSM to break the single-cycle squarer→accumulator→compare→FSM chain; this is the
   dominant critical path for both designs (baseline 43 nets, advanced 73–75 nets). Not
   implemented in Phase 10B.
