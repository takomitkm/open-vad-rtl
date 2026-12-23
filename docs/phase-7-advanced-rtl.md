# Phase 7 — Advanced PCM RTL Implementation and Verification

Date: 2026-12-23. Implemented the Phase 6 selected algorithm in portable synthesizable RTL.
The original Phase 3 baseline (`rtl/pcm_vad.sv`) is unchanged and remains the comparison point.

## RTL structure

`rtl/pcm_vad_adv.sv` contains independently testable modules:

| Module | Function |
|---|---|
| `pcm_vad_adv_energy` | Frame mean-square energy (same fixed-point contract as Phase 3) |
| `pcm_vad_adv_zcr` | Zero-crossing count (sign-bit transitions over accepted frame samples) |
| `pcm_vad_adv_gate` | ZCR EMA + energy EMA, steady/music_like gate |
| `pcm_vad_adv_fsm` | Hysteresis/confirmation FSM with music_like forcing quiet |
| `pcm_vad_adv` | Top-level integration; same core ports plus `frame_zcr` |

No vendor primitives, no inferred latches, no memories, no floating point. Parameter domain
checks from Phase 4.2 are repeated with unique tokens: `CHECKFAIL_FRAME_LEN`,
`CHECKFAIL_SAMPLE_W`, `CHECKFAIL_ONSET_THRESH`, `CHECKFAIL_HYSTERESIS`,
`CHECKFAIL_ONSET_FRAMES`, `CHECKFAIL_OFFSET_FRAMES`, `CHECKFAIL_ZCR_MAX`,
`CHECKFAIL_EMA_SHIFT`, `CHECKFAIL_MOD_SHIFT`.

## Fixed-point contract

| State | Width | Semantics |
|---|---:|---|
| energy | 31-bit unsigned | `(sum x_i^2) >> 8`, max `2^31-1` |
| zcr | 8-bit unsigned | sign-bit changes over the 256-sample frame |
| zema_q8 | 16-bit unsigned Q8 | `zcr << 8`, EMA `x += (target - x) >> 6` |
| eema_q8 | 39-bit unsigned Q8 | `energy << 8`, EMA `x += (target - x) >> 6` |
| eema | 31-bit unsigned | `eema_q8 >> 8` |
| steady | 1 bit | `|energy - eema| <= (eema >> 3)` |
| music_like | 1 bit | `(zema_q8 > 122*256) && steady` |
| FSM | 1+2+3 bits | LISTENING/SPEECH, onset/quiet counters; onset `>=`, offset `<`; music_like forces quiet |

First frame after reset initializes both EMAs to the current frame's values. Reset clears all
state, counters and event pulses. Derived widths and the arithmetic shift are explicit; signed
differences use `$signed` with arithmetic `>>>`.

## Verification evidence

| Check | Command | Result |
|---|---|---|
| Verilator lint | `verilator --lint-only -Wall --top-module pcm_vad_adv rtl/pcm_vad_adv.sv` | exit 0, 0 warnings |
| Icarus compile | `iverilog -g2012 -o runs/obj_dir/pcm_vad_adv.vvp rtl/pcm_vad_adv.sv` | exit 0 |
| Yosys synthesis | `yosys -p "read_verilog -sv rtl/pcm_vad_adv.sv; synth -top pcm_vad_adv; stat"` | exit 0, 0 warnings, 0 memories |
| Cocotb differential | `tests/run_adv_cocotb.py` | 4/4 tests pass |
| Formal (bounded) | `formal/vad_adv_formal.sv` depth 24 | PASSED, 4.4 s / 63.5 MB |
| Post-synthesis sim | netlist + `/usr/share/yosys/simcells.v` smoke TB | `POSTSYN_RESULT=PASS` |
| Parameter probes | `ZCR_MAX=256`, `EMA_SHIFT=0`, `MOD_SHIFT=31`, `FRAME_LEN=1` | rejected in Verilator and Yosys with expected tokens |

Cocotb tests (`tests/test_adv.py`):

1. `adv_matches_model_random`: 3 seeds × 60 frames × 256 samples with random invalid-sample
   gaps; compares `frame_valid`, `frame_energy`, `frame_zcr`, `speech_active`, `speech_start`,
   `speech_end` every cycle against `model/candidate_vad.py` — bit-exact.
2. `adv_silence_and_reset`: digital silence and reset mid-frame.
3. `adv_directed_patterns`: silence, constant 1000, alternating full-scale (±32768) stress
   (high-ZCR steady → music_like), bursty onset/offset, random noise.
4. `adv_real_audio_subset`: 4 held-out recordings (clean, music-only, music5, music0), first
   120 frames each, driven through RTL and compared with the Python fixed-point model.

Logs: `log/adv-lint.log`, `log/adv-synth.log`, `log/adv-cocotb.log`,
`log/phase-7-adv/formal-smtbmc.log`, `log/phase-7-adv/post-synth-run.log`.

## Synthesis / PPA comparison (generic Yosys cells, local Yosys 0.52)

| Module / design | Cells | FFs | Memories |
|---|---:|---:|---:|
| Phase 3/4.2 baseline `pcm_vad` (local) | 2148 | 87 | 0 |
| `pcm_vad_adv` total | 3705 | 161 | 0 |
| — energy | 1972 | 79 | 0 |
| — gate (EMA + steady) | 1527 | 57 | 0 |
| — zcr | 58 | 18 | 0 |
| — fsm | 148 | 8 | 0 |
| — top glue | 4 | 0 | 0 |

Delta vs baseline: +1557 cells, +74 FFs. The gate's 39-bit EMA add/subtract/compare dominates
the increase; no memories and no new multipliers beyond the baseline squarer. These are generic
cells, not physical area.

## Real-audio results (from Phase 6, same evaluation protocol)

Held-out TEST split: clean F1 0.9912 (baseline 0.9965); music-only FPR 0.0784 vs 0.9911
(FA/hour 17,637 vs 222,986); mixed 20/10/5/0 dB F1 0.9912/0.9881/0.9773/0.8705. RTL matches
the fixed-point model on the 4-recording subset above. Limitations: small corpus, only MUSAN
music as non-speech (noise subset pending), no negative formal control for the advanced
harness, no gate-level timing/area analysis.

## Reproduction

```bash
export LD_LIBRARY_PATH=~/workspace/_openvad_mig/python312/lib
cd ~/workspace/open-vad-rtl
bash scripts/run-adv-tests.sh
# optional formal:
yosys -q -p "read_verilog -formal -sv formal/vad_adv_formal.sv rtl/pcm_vad_adv.sv; prep -top vad_adv_formal; async2sync; chformal -lower; write_smt2 runs/formal/vad_adv_formal.smt2"
python3 scripts/timed_run.py yosys-smtbmc -s z3 -t 24 runs/formal/vad_adv_formal.smt2 log/phase-7-adv/formal-smtbmc.log
```
