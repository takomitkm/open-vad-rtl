# Architecture — PCM-domain VAD baseline (`rtl/pcm_vad.sv`)

Scope: one synchronous, vendor-independent PCM-domain voice-activity detector. No vendor
primitives, no FPGA-specific cells, no vendor firmware dependency. ESP32-P4 is a public
functional reference only (see `docs/baseline-algorithm.md`).

## Reference profile (initial implementation profile, not an immutable decision)

| Parameter | Value | RTL parameter | Configurable |
|---|---|---|---|
| Input | PCM, mono | — | — |
| Sampling rate | 8 kHz | — | (external) |
| Sample width | signed 16-bit | `SAMPLE_W = 16` | no |
| Frame length | 256 samples | `FRAME_LEN = 256` | yes (power of two) |
| Frame duration | 32 ms | — | derived |
| Input handshake | `sample_valid` | — | — |
| Clock domain | one synchronous clock | — | — |
| Reset | synchronous active-low | `rst_n` | — |

Configuration is carried by RTL parameters, not by a bus: `FRAME_LEN`, `ONSET_THRESH`,
`OFFSET_THRESH`, `ONSET_FRAMES`, `OFFSET_FRAMES`. A configuration register interface is a
later-phase extension; it is deliberately absent here.

## Block diagram

```mermaid
flowchart TD
  A["pcm_sample 16-bit signed"] --> B["square: signed 16x16 multiply, keep bits 30:0 (SQ_W=31)"]
  C["sample_valid"] --> D["idx counter 0..FRAME_LEN-1 (IDX_W=8)"]
  D --> E["frame_complete = sample_valid and idx == FRAME_LEN-1"]
  B --> F["acc adder ACC_W=39, zero-extended square"]
  F --> G["energy_next = acc[38:8] (31-bit unsigned, truncation, no rounding)"]
  E --> H["registers: acc, idx, frame_energy, frame_valid, FSM, counters"]
  G --> H
  H --> I["FSM LISTENING / SPEECH with onset_cnt, quiet_cnt"]
  I --> J["speech_active, speech_start, speech_end, frame_valid, frame_energy"]
```

## Datapath

1. `square_full = pcm_sample * pcm_sample` — signed 16 x signed 16 -> 32-bit signed product.
   Because |x| <= 2^15, x^2 <= 2^30, so bit 31 of the product is always 0 and the information
   is fully contained in bits [30:0]. `square = square_full[30:0]` (unsigned, `SQ_W = 31`).
   Negative and positive samples produce the same square (see `docs/fixed-point.md`).
2. `sum_next = acc + {{ACC_W-SQ_W{1'b0}}, square}` — the square is zero-extended to `ACC_W`
   explicitly; no implicit width change is left to the tool. `acc` is `ACC_W = 39` bits.
3. `energy_next = sum_next[ACC_W-1:SHIFT]` with `SHIFT = $clog2(FRAME_LEN) = 8`, i.e. the
   integer average energy `E = (1/N) sum x_i^2`, truncated, 31-bit unsigned (`ENERGY_W = 31`).
4. `frame_complete = sample_valid && (idx == FRAME_LEN-1)`. The energy, `frame_valid` and the
   FSM update are all registered on the same clock edge, so the detector consumes one sample
   per accepted sample and never stalls a frame.

## State machine

Two states, one bit of state: `LISTENING` (0) and `SPEECH` (1).

* LISTENING: if `energy_next >= ONSET_THRESH`, `onset_cnt` increments, otherwise it is cleared.
  When `onset_cnt == ONSET_FRAMES-1` on an active frame, `speech_start` is asserted for one
  clock, `speech_active` goes high, `onset_cnt` is cleared and the state moves to SPEECH.
* SPEECH: if `energy_next < OFFSET_THRESH`, `quiet_cnt` increments, otherwise it is cleared.
  When `quiet_cnt == OFFSET_FRAMES-1` on a quiet frame, `speech_end` is asserted for one clock,
  `speech_active` goes low, both counters are cleared and the state returns to LISTENING.
* The FSM is evaluated only on `frame_complete`, i.e. once per frame. Counters saturate at
  `N-1` and are never allowed to wrap.

`ONSET_THRESH` and `OFFSET_THRESH` implement hysteresis: with `OFFSET_THRESH < ONSET_THRESH`
a frame whose energy lies between the two thresholds keeps the current state (it neither
confirms onset nor counts as quiet). Threshold equality is deterministic and documented in
`docs/interfaces.md`.

## Clocking and reset

* Single clock `clk`; all state is `always_ff @(posedge clk)`.
* `rst_n` is synchronous and active low. While it is low the accumulator, index, counters,
  state, `frame_valid`, `frame_energy` and the event pulses are all cleared. Reset takes
  effect on the next rising edge, so a reset in the middle of a frame discards the partial
  frame (verified in `tests/test_frame.py::reset_discards_incomplete_frame`).
* There is no internal clock gating, no divided clock and no asynchronous reset in this phase.

## Latency

| Quantity | Value |
|---|---|
| Samples per frame | `FRAME_LEN` = 256 |
| `frame_valid` timing | one clock after the last valid sample of a frame (registered with the new energy) |
| `speech_start` / `speech_end` timing | same clock edge as the `frame_valid` that confirms the event |
| Confirmation latency | `ONSET_FRAMES` frames (default 3 -> 3 x 32 ms = 96 ms) before `speech_start` |
| Hangover / end latency | `OFFSET_FRAMES` frames (default 5 -> 5 x 32 ms = 160 ms) before `speech_end` |
| Sample-acceptance latency | 0 clocks of stall; one sample accepted per `sample_valid` cycle |

## Known limitations (this phase)

* Fixed thresholds; no adaptive noise estimation, no statistical classifier, no frequency
  analysis, no PDM decimation, no ring buffering.
* Energy is computed on the raw PCM stream; no pre-emphasis, no windowing, no DC removal.
* No claim about detection accuracy, robustness to noise or equivalence to any ESP32-P4
  configuration. Random synthetic streams are used for RTL/model equivalence only.

## Future extension points (explicitly not implemented here)

* Configuration register interface (thresholds, counters, frame length) instead of parameters.
* Optional DC-blocking / pre-emphasis stage ahead of the energy accumulator.
* Adaptive noise-floor estimation feeding `ONSET_THRESH` / `OFFSET_THRESH`.
* Frequency-domain or statistical features instead of, or in addition to, frame energy.
* PDM decimation front end and audio ring buffering (later phases).
