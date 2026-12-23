# Baseline algorithm — frame-energy VAD with hysteresis

This is the first functional PCM-domain VAD baseline: a correct, synthesizable, reproducible
detector, deliberately **not** a finished high-accuracy speech detector.

## Algorithm

1. Accept samples only when `sample_valid` is high; accumulate their squares into a 39-bit
   accumulator and count them with an 8-bit frame index.
2. At the end of every `FRAME_LEN`-sample frame, compute the truncated mean square
   `E = sum(x_i^2) >> log2(FRAME_LEN)` (31-bit unsigned, units LSB^2) and hand it to the
   detector in the same clock cycle as `frame_valid`.
3. LISTENING: `E >= ONSET_THRESH` increments `onset_cnt`, otherwise `onset_cnt` is cleared.
   Reaching `ONSET_FRAMES` consecutive active frames asserts `speech_start` (one clock),
   raises `speech_active` and enters SPEECH.
4. SPEECH: `E < OFFSET_THRESH` increments `quiet_cnt`, otherwise `quiet_cnt` is cleared.
   Reaching `OFFSET_FRAMES` consecutive quiet frames asserts `speech_end` (one clock), lowers
   `speech_active` and returns to LISTENING.

The detector is a hysteresis (Schmitt-trigger) detector on frame energy: it needs more energy
to start than to stop. The band between `OFFSET_THRESH` and `ONSET_THRESH` is the region in
which the current state is kept.

## Exact counter semantics (no off-by-one)

* Counters are unsigned and saturate at `N-1` (`ON_LAST = ONSET_FRAMES-1`,
  `OFF_LAST = OFFSET_FRAMES-1`); they can never wrap.
* The trigger condition is `counter == N-1` evaluated on the qualifying frame, so the event
  fires on the **N-th consecutive qualifying frame**: `ONSET_FRAMES=3` means three consecutive
  frames at or above the onset threshold, and the event appears with the `frame_valid` of the
  third frame.
* Any non-qualifying frame clears the counter, so a single quiet frame breaks an onset run and
  a single loud frame breaks a quiet run.
* When the event fires, the counter that triggered it is cleared, and both counters are cleared
  on every state change, so the next run starts from zero. There is no "already active" or
  "already idle" repetition: `speech_start` cannot fire twice without an intervening
  `speech_end`, and vice versa (verified in simulation and formally).
* Because the FSM is evaluated only on `frame_complete`, a gap in the input stream delays the
  next frame boundary but never changes the per-frame decision.

## Determinism of threshold comparisons

* Onset: `>=` — energy equal to `ONSET_THRESH` counts as speech.
* Offset: `<` — energy equal to `OFFSET_THRESH` does **not** count as quiet.
* The comparisons use the 31-bit truncated mean square, so a frame whose untruncated mean is
  just below a threshold by less than 1 LSB^2 is treated identically to the threshold value
  for the onset test. This is documented, deterministic, and covered by
  `test_energy.threshold_equality_is_inclusive_on_onset` and
  `test_energy.offset_equality_is_exclusive`.

## What is deliberately absent

No adaptive noise estimation, no noise-floor tracking, no initialisation window, no statistical
classifier, no spectral features, no DC removal or pre-emphasis, no PDM decimation, no ring
buffer, no configuration bus, no power management. Nothing here is tuned for a particular
noise environment.

## No performance claim

No claim of robustness to noise, of detection accuracy, of word-error rate or of equivalence
to any commercial or vendor implementation is made in this phase. Synthetic random streams are
used only to compare the RTL with the independent Python model; they are not an accuracy
evaluation. Any future accuracy statement requires a real-speech corpus with a documented
protocol.

## Relationship to the ESP32-P4 public reference

`docs/esp32p4-audit.md` (Phase 2A research) records that the ESP32-P4 TRM defines the energy of
a speech frame as the mean square of one frame of data and that the hardware computes the sum
of squares of one frame in real time, with a minimum-energy threshold and an initialisation
window in the order of 100-200 frames plus adaptive noise handling. This baseline shares only
the frame-mean-square energy idea. It does **not** implement an initialisation window,
adaptive noise estimation, or any vendor-specific threshold policy, and its 8 kHz / 256-sample
profile is our own initial profile: it is **not** verified to be equivalent to any ESP32-P4
configuration. No equivalence to ESP32-P4 is claimed.

## Future extension points

1. Replace parameters with a configuration register interface (frame length, both thresholds,
   both confirmation counts).
2. Add optional pre-processing ahead of the accumulator (DC blocking, pre-emphasis).
3. Feed the thresholds from an adaptive noise-floor estimator, keeping the FSM and counter
   semantics unchanged so that the existing tests remain valid.
4. Add features beyond frame energy (spectral flatness, zero-crossing rate) as parallel
   evidence combined by the same confirmation counters.
5. Add PDM decimation and audio buffering in later phases, behind the same `sample_valid`
   handshake.
