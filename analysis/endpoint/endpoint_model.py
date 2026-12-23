#!/usr/bin/env python3
"""Phase 9 host-side endpoint reference: ring buffer + pre-roll/post-roll segment capture.

Architecture Option A: ASIC streams decimated PCM samples continuously to the MCU and emits
speech_start / speech_end event pulses; the MCU keeps a local ring buffer and uploads only
completed speech segments. Raw continuous audio never crosses the MCU->network boundary.

Timing contract (16 kHz, FRAME_LEN=256, 16 ms frames):
  - Each accepted PCM sample increments the host absolute sample index n (n = samples written).
  - A VAD event is asserted on the same clock as frame_valid for the confirming frame; at that
    point the last sample of the frame has been written, so the frame spans [n-256, n-1] and
    the event boundary index is n.
  - On speech_start at boundary index e_start: capture_start = max(0, e_start - PRE_ROLL).
  - On speech_end at boundary index e_end: capture_end = e_end + POST_ROLL (host waits until
    that many samples have arrived, then emits the segment).
  - Samples between events are retained in the ring; if a segment's start is older than the
    oldest sample still in the ring, the segment is clipped and marked overrun.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Segment:
    start: int
    end: int                      # exclusive absolute sample index
    samples: list[int]
    clipped_start: bool = False
    dropped_samples: int = 0


@dataclass
class HostEndpoint:
    capacity: int = 16000         # ring capacity in samples (1 s @ 16 kHz = 32 KB)
    pre_roll: int = 4800          # 300 ms @ 16 kHz
    post_roll: int = 3200         # 200 ms @ 16 kHz

    def __post_init__(self) -> None:
        if self.capacity <= 0 or self.pre_roll < 0 or self.post_roll < 0:
            raise ValueError("invalid buffer configuration")
        self._ring: list[int] = [0] * self.capacity
        self._written = 0
        self._active = False
        self._cap_start: int | None = None
        self._cap_end: int | None = None
        self.segments: list[Segment] = []
        self.overruns = 0
        self.wraps = 0

    @property
    def oldest_available(self) -> int:
        return max(0, self._written - self.capacity)

    @property
    def written(self) -> int:
        return self._written

    def write(self, sample: int) -> int:
        """Write one PCM sample; returns the new absolute written count."""
        idx = self._written % self.capacity
        if self._written >= self.capacity:
            self.wraps += 1
        self._ring[idx] = int(sample)
        self._written += 1
        if self._cap_end is not None and self._written >= self._cap_end:
            self._emit_segment()
        return self._written

    def on_speech_start(self) -> None:
        if self._active:
            return
        self._active = True
        self._cap_start = max(0, self._written - self.pre_roll)
        self._cap_end = None

    def on_speech_end(self) -> None:
        if not self._active:
            return
        self._active = False
        self._cap_end = self._written + self.post_roll
        if self._cap_end <= self._written:
            self._emit_segment()

    def _emit_segment(self) -> None:
        assert self._cap_start is not None and self._cap_end is not None
        start, end = self._cap_start, self._cap_end
        oldest = self.oldest_available
        clipped = start < oldest
        dropped = 0
        if clipped:
            dropped = oldest - start
            start = oldest
            self.overruns += 1
        if end > self._written:
            end = self._written
        samples = [self._ring[i % self.capacity] for i in range(start, end)]
        self.segments.append(Segment(start, end, samples, clipped, dropped))
        self._cap_start = None
        self._cap_end = None
        self._active = False
