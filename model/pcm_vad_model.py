"""Independent integer golden model of the PCM VAD baseline.

This file is written from the specification only; it shares no code with the RTL and
imports nothing from the RTL, the testbench or the tests. All arithmetic is Python
integer arithmetic with the widths stated in docs/fixed-point.md.

Energy (unsigned, unit = 1 LSB^2 of the signed 16-bit input):
    E = (sum of x_i^2 over frame_len samples) >> shift,  shift = log2(frame_len)
No rounding term is added: the shift truncates toward zero (inputs are non-negative).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FrameResult:
    """What the hardware publishes in the one clock cycle after the frame completed."""
    index: int
    energy: int
    frame_valid: bool
    speech_active: bool
    speech_start: bool
    speech_end: bool


class PcmVadModel:
    LISTENING = 0
    SPEECH = 1

    def __init__(self, frame_len: int = 256, sample_width: int = 16,
                 onset_thresh: int = 1_000_000, offset_thresh: int = 250_000,
                 onset_frames: int = 3, offset_frames: int = 5) -> None:
        """Enforce the same legal parameter domain as rtl/pcm_vad.sv (Phase 4.2).

        Legal domain: frame_len >= 2 and power of two; sample_width == 16;
        0 <= onset_thresh <= 2^31-1; 0 <= offset_thresh <= onset_thresh;
        onset_frames >= 1; offset_frames >= 1.
        """
        if frame_len < 2 or (frame_len & (frame_len - 1)) != 0:
            raise ValueError("CHECKFAIL_FRAME_LEN: frame_len must be a power of two >= 2")
        if sample_width != 16:
            raise ValueError("CHECKFAIL_SAMPLE_W: sample_width must be 16")
        energy_w = 2 * sample_width - 1
        energy_max = (1 << energy_w) - 1
        if onset_thresh < 0 or onset_thresh > energy_max:
            raise ValueError("CHECKFAIL_ONSET_THRESH: onset_thresh must be in 0..2^31-1")
        if offset_thresh < 0 or offset_thresh > onset_thresh:
            raise ValueError("CHECKFAIL_HYSTERESIS: offset_thresh must be in 0..onset_thresh")
        if onset_frames < 1:
            raise ValueError("CHECKFAIL_ONSET_FRAMES: confirmation counts must be >= 1")
        if offset_frames < 1:
            raise ValueError("CHECKFAIL_OFFSET_FRAMES: confirmation counts must be >= 1")
        self.frame_len = frame_len
        self.sample_width = sample_width
        self.shift = frame_len.bit_length() - 1
        self.energy_w = energy_w
        self.energy_max = energy_max
        self.onset_thresh = onset_thresh
        self.offset_thresh = offset_thresh
        self.onset_frames = onset_frames
        self.offset_frames = offset_frames

        self.sq_max = (1 << (sample_width - 1)) ** 2          # 2^30 for 16-bit samples
        self.acc_max = frame_len * self.sq_max                # 2^38 for 256 samples
        self.energy_max = self.acc_max >> self.shift          # 2^30

        self._acc = 0
        self._idx = 0
        self._state = self.LISTENING
        self._onset_cnt = 0
        self._quiet_cnt = 0
        self._frame_index = 0

    # -- helpers ---------------------------------------------------------
    @staticmethod
    def _clamp_signed(value: int, width: int) -> int:
        """Two's-complement range of a `width`-bit signed integer."""
        lo, hi = -(1 << (width - 1)), (1 << (width - 1)) - 1
        return max(lo, min(hi, value))

    def square(self, sample: int) -> int:
        """x^2 with the input clamped to the signed sample range (RTL input is a wire)."""
        x = self._clamp_signed(sample, self.sample_width)
        return x * x

    def mean_square(self, frame: list[int]) -> int:
        total = sum(self.square(s) for s in frame)
        assert total <= self.acc_max, "accumulator overflow is impossible by design"
        return total >> self.shift

    # -- frame stream ----------------------------------------------------
    def push(self, sample: int, valid: bool = True) -> FrameResult | None:
        """Push one input cycle. Returns a FrameResult on the cycle a frame completes."""
        if not valid:
            return None                                    # frame state is preserved
        self._acc += self.square(sample)
        self._idx += 1
        if self._idx != self.frame_len:
            return None
        energy = self._acc >> self.shift
        self._acc = 0
        self._idx = 0
        return self._decide(energy)

    def _decide(self, energy: int) -> FrameResult:
        start = end = False
        if self._state == self.LISTENING:
            if energy >= self.onset_thresh:
                if self._onset_cnt == self.onset_frames - 1:
                    self._onset_cnt = 0
                    self._quiet_cnt = 0
                    self._state = self.SPEECH
                    start = True
                else:
                    self._onset_cnt += 1
            else:
                self._onset_cnt = 0
        else:
            if energy < self.offset_thresh:
                if self._quiet_cnt == self.offset_frames - 1:
                    self._onset_cnt = 0
                    self._quiet_cnt = 0
                    self._state = self.LISTENING
                    end = True
                else:
                    self._quiet_cnt += 1
            else:
                self._quiet_cnt = 0
        result = FrameResult(self._frame_index, energy, True,
                             self._state == self.SPEECH, start, end)
        self._frame_index += 1
        return result

    def run(self, samples: list[int], valids: list[bool] | None = None) -> list[FrameResult]:
        """Run a whole stream; returns one FrameResult per completed frame."""
        out: list[FrameResult] = []
        for i, s in enumerate(samples):
            v = True if valids is None else valids[i]
            r = self.push(s, v)
            if r is not None:
                out.append(r)
        return out


if __name__ == "__main__":
    m = PcmVadModel()
    print("frame_len", m.frame_len, "shift", m.shift, "acc_max", m.acc_max, "energy_max", m.energy_max)
    quiet = [0] * 256
    loud = [1000] * 256
    results = m.run(quiet * 2 + loud * 4 + quiet * 8)
    for r in results:
        print(r)
