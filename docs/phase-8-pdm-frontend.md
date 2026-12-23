# Phase 8 — PDM Microphone Frontend

Date: 2026-12-23. Implemented an independently designed, synthesizable CIC PDM-to-PCM frontend
in `rtl/pdm_frontend.sv` with a bit-exact Python reference in `model/pdm_cic_model.py`.
The PCM VAD core remains independent (baseline and advanced cores do not instantiate the PDM block).

## Research summary (public PDM microphone interface)

- PDM MEMS microphones take an external clock (commonly in the 1–3.2 MHz range; 2.048 MHz and
  3.072 MHz are common) and return a 1-bit data stream sampled on a documented clock edge
  (rising or falling per microphone datasheet).
- Typical system use: PDM clock 2.048 MHz, decimation 128 → 16 kHz PCM; or 1.024 MHz / 64 → 16 kHz.
- No physical microphone or board was selected in this phase (not authorized); the interface is
  specified in terms of clock/data/edge and valid handshake only.

## Architecture and interface contract

- **Clock ownership**: first implementation takes an **external `pdm_clk` input**. The block does
  not generate the microphone clock. `pdm_data` is sampled on the rising edge of `pdm_clk`.
- **Clock domain**: the frontend runs entirely in the `pdm_clk` domain. If the downstream PCM VAD
  runs on the same `pdm_clk`, no CDC is needed (VAD `sample_valid` is driven by `pcm_valid` every
  `DECIM_RATIO` cycles). If the VAD runs on another clock, `pcm_valid`/`pcm_sample` must be
  synchronized outside this block.
- **Output**: `pcm_valid` is a one-`pdm_clk`-cycle pulse; `pcm_sample` is signed 16-bit two's
  complement. Decimation ratio is a parameter (default 128), output rate = `pdm_clk / DECIM_RATIO`
  (2.048 MHz / 128 = 16 kHz).
- **Reset**: synchronous active-low `rst_n`; clears integrators, comb delays, counters, output.
- **Startup/settling**: the first `CIC_ORDER` decimated outputs are suppressed (`pcm_valid` low);
  `pcm_valid` starts on the (CIC_ORDER+1)-th decimated output (4th for order 3). At 2.048 MHz this
  is 512 pdm_clk cycles (0.25 ms) after reset before the first valid PCM sample.

## Decimator choice

- **CIC (order 3, R=128, differential delay M=1)** selected for the first implementation:
  multiplier-free, small (1344 generic Yosys cells, 0 memories), arbitrary power-of-two ratio
  via parameters.
- CIC + compensation FIR and direct FIR decimators were analyzed but not implemented: a
  compensation FIR adds coefficient/quantization/verification work and multipliers; direct FIR
  needs many multipliers. The CIC-only passband droop is measured and documented below; a
  compensation FIR remains a documented follow-up if the application requires a flatter response.
- No decimation ratio is hard-coded from the old TinyTapeout example; `DECIM_RATIO` is a
  parameter (default 128, power of two >= 32; 64/128/256 are legal with order 3).

## Fixed-point widths and bounds

| Quantity | Width | Range / justification |
|---|---:|---|
| input bit | 1 | maps 1→+1, 0→−1 (2-bit signed) |
| `CIC_W` | `2 + CIC_ORDER*log2(DECIM_RATIO)` = 23 bits signed | worst case ±R^N = ±2^21 fits 23-bit signed |
| `SHIFT` | `CIC_ORDER*log2(R) - (PCM_W-1)` = 6 | scale ±2^21 → ±2^15, saturate to signed 16-bit |
| output | 16-bit signed | saturating at −32768/+32767 |
| decimation counter | 7 bits | 0..127 |
| output/startup counter | 4 bits | counts to 15; valid after CIC_ORDER outputs |

Parameter checks: `DECIM_RATIO` power of two >= 32, `CIC_ORDER` 1..4, `PCM_W == 16`,
`SHIFT >= 0`; unique `CHECKFAIL_PDM_*` tokens in Verilator/Yosys (generate `$error`) and Icarus
(`$fatal` in `` `ifndef SYNTHESIS ``).

## Verification evidence

| Check | Command | Result |
|---|---|---|
| Verilator lint | `verilator --lint-only -Wall --top-module pdm_frontend rtl/pdm_frontend.sv` | exit 0, 0 warnings |
| Icarus compile | `iverilog -g2012 -o runs/obj_dir/pdm_frontend.vvp rtl/pdm_frontend.sv` | exit 0 |
| Yosys synthesis | `yosys -p "read_verilog -sv rtl/pdm_frontend.sv; synth -top pdm_frontend; stat"` | exit 0, 1344 cells, 0 memories; 6 benign "Replacing memory with registers" warnings for small register arrays |
| Cocotb differential | `tests/run_pdm_cocotb.py` | 2/2 tests pass, bit-exact vs `model/pdm_cic_model.py` |

Cocotb stimulus (`tests/test_pdm.py`):
all-zero, all-one, alternating, random bits; first-order sigma-delta modulated sine at
1/4/8/12 kHz; SDM DC levels 0.25/0.5/0.75; reset before/after. Every `pcm_valid` and
`pcm_sample` is compared cycle-by-cycle with the Python model.

## Frequency response (CIC order 3, R=128, f_pdm=2.048 MHz, f_pcm=16 kHz)

Theoretical CIC magnitude `|sin(pi f R / f_pdm)/(R sin(pi f / f_pdm))|^3`:

| Frequency | Gain |
|---:|---:|
| 0 Hz | 0.00 dB |
| 500 Hz | −0.04 dB |
| 1 kHz | −0.17 dB |
| 2 kHz | −0.67 dB |
| 3.4 kHz | −1.97 dB |
| 4 kHz | −2.74 dB |
| 6 kHz | −6.33 dB |
| 8 kHz | −11.77 dB |
| 10 kHz | −19.64 dB |
| 12 kHz | −31.36 dB |
| 16 kHz | null (CIC zero) |

Empirical SDM check (first-order modulator, 0.8 full-scale sine): 1 kHz RMS ratio 1.016 vs
theory, 4 kHz ratio 0.902; 8 kHz SDM stimulus itself is near-Nyquist and not a reliable
amplitude reference (documented limitation). This is a documented CIC droop, not a defect; a
compensation FIR is deferred.

## Limitations

- No compensation FIR yet; passband droop at 4 kHz is −2.74 dB and at 8 kHz −11.77 dB.
- No real PDM microphone captures; stimulus is synthetic SDM + digital patterns. Not a claim of
  real microphone performance.
- No physical microphone/board selected; clock range/edge assumptions are generic public PDM
  interface assumptions and must be checked against a chosen part in a later phase.
- No formal properties for the PDM block yet; differential simulation + lint + synthesis only.
- PCM VAD remains independently usable without this frontend (no changes to `rtl/pcm_vad.sv`
  or `rtl/pcm_vad_adv.sv`).

## Reproduction

```bash
export LD_LIBRARY_PATH=~/workspace/_openvad_mig/python312/lib
cd ~/workspace/open-vad-rtl
bash scripts/run-pdm-tests.sh
tools/venv/bin/python analysis/pdm/response.py
```
