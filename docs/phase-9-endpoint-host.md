# Phase 9 — Speech Endpointing, Audio Transport, and Host Integration Architecture

Date: 2026-12-23. This phase defines the endpoint/host architecture and implements a host-side
reference model (`analysis/endpoint/endpoint_model.py`) with tests (`analysis/endpoint/test_endpoint.py`).
No MCU/Wi-Fi/Agent stack or production network code is added to the RTL repository.

## Architecture evaluation: Option A vs Option B

| Criterion | Option A — host-side ring buffer (selected) | Option B — ASIC/external-memory segment buffer |
|---|---|---|
| On-chip memory | none (ASIC streams PCM + events) | 300 ms @ 16 kHz/16-bit = 9.6 KB; @ 8 kHz = 4.8 KB + control/arbitration; needs SRAM macro or large register array (not acceptable as registers) |
| Pins / interface | parallel PCM stream + event/IRQ (or I2S) | memory interface + PCM readout, more pins/arbitration |
| Area/cost | small ASIC; MCU owns buffer | larger die/pins/cost; external memory adds board complexity |
| Latency to upload | after speech_end + post-roll, MCU has samples | after segment complete + readout |
| Complexity | host reference in software; ring buffer tested | hardware buffer + overrun/arbitration + host readout protocol |
| Raw audio boundary | ASIC→MCU continuous PCM; MCU→network only completed segments | same boundary but segment assembled on-chip |

**Decision: Option A (host-side ring buffer) for the first reference system.** It avoids assuming
on-chip SRAM that a small ASIC does not have, keeps the ASIC small, and lets the MCU (which
already has SRAM) handle pre-roll/post-roll and upload. Option B is deferred; if a fully
self-contained segment-buffering chip becomes a product requirement, the memory/area trade-off
must be presented to the user before committing.

## Endpoint semantics

Parameters (defaults): 16 kHz, 16-bit mono, `FRAME_LEN=256` (16 ms), pre-roll 300 ms (4800
samples), post-roll 200 ms (3200 samples), onset confirmation 3 frames, offset confirmation 5
frames, offset hangover = 5 frames (80 ms) before `speech_end` event.

Timing contract:

- Host absolute sample index `n` = number of PCM samples written so far.
- VAD event pulses are asserted on the same clock as `frame_valid` of the confirming frame; at
  that point the frame's last sample has been written, so the frame spans `[n-256, n-1]` and
  the event boundary index is `n`.
- `speech_start` at boundary `e_start`: capture starts at `max(0, e_start - PRE_ROLL)` — this
  includes samples that arrived before onset confirmation (no discarding of pre-confirmation
  audio).
- `speech_end` at boundary `e_end`: capture ends at `e_end + POST_ROLL`; the host keeps writing
  until that index is reached, then emits the segment.
- The ASIC does not need to know about pre-roll/post-roll; it streams PCM continuously and
  emits events. The host reconstructs the exact sample range.
- Buffer wrap: circular buffer indexed by `absolute_index % capacity`; writes overwrite the
  oldest samples.
- Overrun: if `capture_start < oldest_available` when the segment is emitted, the segment is
  clipped to `oldest_available`, `clipped_start=True`, `dropped_samples` recorded, and
  `overruns` incremented. If a speech segment is longer than capacity, the oldest part is
  dropped and flagged — never silently.
- Underrun: reading beyond `written` is clamped to `written` (no invented samples).
- Simultaneous read/write: writes happen first at each sample; event handling and segment
  emission happen after the write of the current sample; deterministic ordering.
- No dropped-sample indication is hidden: `Segment.clipped_start` / `dropped_samples` and
  `HostEndpoint.overruns` expose it.

## Interfaces (portable choices)

First reference interface (abstract parallel PCM + events; testbench-friendly):

| Signal | Direction (ASIC→MCU) | Meaning |
|---|---|---|
| `pcm_valid` | output | one-cycle pulse per decimated PCM sample |
| `pcm_sample[15:0]` | output | signed PCM sample (16-bit) |
| `speech_start` | output | one-cycle pulse at confirmed onset (aligned with `frame_valid`) |
| `speech_end` | output | one-cycle pulse at confirmed offset |
| `speech_active` | output | level status |
| `frame_valid` | output | one-cycle frame boundary pulse (16 ms cadence) |

The PDM frontend (Phase 8) and PCM VAD can share the `pdm_clk` domain; `pcm_valid` from the
frontend drives the VAD `sample_valid`. For a serial chip interface later, I2S/PCM audio output
and an IRQ/event pin are the natural mapping; SPI could carry status/configuration. They are
documented options, not implemented in this phase. The abstract parallel interface stays
available for testbenches.

## Host reference model / pseudocode

```python
# HostEndpoint (analysis/endpoint/endpoint_model.py)
on_pcm_sample(s):        ring[written % capacity] = s; written += 1
on_speech_start():       if not active: active=True; cap_start=max(0, written - pre_roll)
on_speech_end():         if active: active=False; cap_end=written + post_roll
# when written reaches cap_end: emit samples[cap_start:cap_end] (clip + flag if overwritten)
# only emitted segments are sent over the network; continuous PCM stays local
```

The host uploads only the emitted segment (with start/end sample indices and overrun flags);
raw continuous PCM never leaves the MCU/ASIC boundary toward the computer/Agent.

## Tests (analysis/endpoint/test_endpoint.py, exit 0)

| Test | Result |
|---|---|
| basic pre/post-roll timing and exact sample range | OK |
| ring wrap with exact sample reconstruction | OK |
| overflow clipping + dropped count + overrun counter | OK |
| zero post-roll immediate emission | OK |
| real-audio capture (CandidateVad events → host segment) | OK, segment `0..237440` samples (14.84 s), exact slice, clipped=False |
| all checks | `endpoint_tests failing= 0` |

Log: `analysis/endpoint/test-endpoint.log`.

## Limitations

- Host reference is a Python model, not an MCU implementation; no vendor SDK/network stack.
- The chosen ring capacity is a host RAM decision (e.g., 1 s = 32 KB at 16 kHz); long
  utterances larger than capacity are clipped and flagged (tested).
- Option B (on-chip segment buffer) is not implemented; requires a separate memory architecture
  decision and user input before committing to that product scope.
- Serial interface (I2S/SPI) and IRQ wiring are documented options only; not implemented.
