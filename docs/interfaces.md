# Interfaces — `pcm_vad`

Module: `rtl/pcm_vad.sv`, module name `pcm_vad`. All signals are synchronous to `clk`.

## Ports

| Direction | Name | Width | Description |
|---|---|---|---|
| input | `clk` | 1 | Single synchronous clock. |
| input | `rst_n` | 1 | Synchronous active-low reset. |
| input | `sample_valid` | 1 | Handshake: a PCM sample is presented on this clock. |
| input | `pcm_sample` | 16, signed | Signed 16-bit PCM sample. |
| output | `frame_valid` | 1 | One-cycle pulse marking the end of a frame. |
| output | `speech_active` | 1 | Level: high while the detector is in the speech state. |
| output | `speech_start` | 1 | One-cycle pulse marking a confirmed speech onset. |
| output | `speech_end` | 1 | One-cycle pulse marking a confirmed speech end. |
| output | `frame_energy` | 31, unsigned | Mean-square energy of the completed frame, in LSB^2. |

## Semantics

1. **Sample acceptance.** `pcm_sample` is consumed only in a cycle where `sample_valid` is
   high. A cycle with `sample_valid` low is ignored completely: the sample is not squared, not
   accumulated and does not advance the frame index.
2. **Frame counting pauses on invalid samples.** `idx` increments only on an accepted sample.
   A frame therefore always contains exactly `FRAME_LEN` accepted samples, regardless of gaps.
   Partial-frame state (accumulator and index) is preserved across gaps; it is destroyed only
   by reset.
3. **`frame_valid` timing.** On the clock edge that accepts the `FRAME_LEN`-th sample of a
   frame, `frame_energy` is updated with the energy of that frame and `frame_valid` is
   asserted. `frame_valid` is high for exactly one clock (the clock after the last accepted
   sample) and is low otherwise.
4. **Event timing.** `speech_start` and `speech_end` are registered on the same edge as the
   `frame_valid` that confirms them. Each is high for exactly one clock. They are mutually
   exclusive: at most one of them can be high in any cycle, and neither can be high in two
   consecutive cycles (verified in `tests/test_fsm.py` and formally, see
   `docs/verification.md`).
5. **Event conditions.**
   * `speech_start` = `ONSET_FRAMES` consecutive frames with `energy >= ONSET_THRESH` while
     the detector is in LISTENING.
   * `speech_end` = `OFFSET_FRAMES` consecutive frames with `energy < OFFSET_THRESH` while the
     detector is in SPEECH.
6. **Reset.** Synchronous, active low, and complete: `acc`, `idx`, `frame_valid`,
   `frame_energy`, the FSM state, both counters and both event pulses are cleared. A reset
   mid-frame discards the partial frame. After reset the detector is in LISTENING with
   `speech_active = 0` and no event.
7. **Output stability between frames.** Between `frame_valid` pulses `frame_energy` holds the
   energy of the most recent completed frame (it does not track a partial frame).
   `speech_active` is a level that changes only at a `speech_start` or `speech_end` pulse.
   `speech_start` and `speech_end` are low unless the current cycle is a confirming frame.
8. **Threshold units.** `ONSET_THRESH` and `OFFSET_THRESH` are unsigned integers in LSB^2, the
   same units as `frame_energy` (the mean square of a 16-bit sample, 0 .. 1073741824).
   They are not normalised, not dB and not floating point. `ONSET_THRESH` must be
   >= `OFFSET_THRESH`; equal values are legal and remove the hysteresis band.
9. **Equality.** Onset uses `>=` (a frame whose energy equals `ONSET_THRESH` counts as active).
   Offset uses `<` (a frame whose energy equals `OFFSET_THRESH` does **not** count as quiet).
   Both comparisons are deterministic; there is no rounding at the comparison.

## Parameters

| Parameter | Default | Meaning | Constraint |
|---|---|---|---|
| `FRAME_LEN` | 256 | samples per frame | power of two, >= 2 |
| `ONSET_THRESH` | 1 000 000 | onset threshold, LSB^2 | <= 2^31-1 |
| `OFFSET_THRESH` | 250 000 | offset threshold, LSB^2 | <= `ONSET_THRESH` |
| `ONSET_FRAMES` | 3 | consecutive active frames to confirm onset | >= 1 |
| `OFFSET_FRAMES` | 5 | consecutive quiet frames to confirm end | >= 1 |

Derived widths: `SQ_W = 31`, `ACC_W = 39`, `SHIFT = $clog2(FRAME_LEN) = 8`,
`ENERGY_W = 31`, `IDX_W = $clog2(FRAME_LEN) = 8`, `ON_CNT_W = $clog2(ONSET_FRAMES+1)`,
`OFF_CNT_W = $clog2(OFFSET_FRAMES+1)`. See `docs/fixed-point.md` for the width derivation.

There is no bus protocol, no register file and no arbitration in this version: the interface is
a single-stream handshake plus configuration parameters, as required for the first baseline.
