"""Bit-exact fixed-point candidate VAD (Phase 6).

Candidate algorithm: frame energy + smoothed zero-crossing rate (ZCR) + energy-modulation
gate + hysteresis/confirmation FSM.

Fixed-point contract (all state widths explicit):
  - energy        : 31-bit unsigned, E = (sum x_i^2) >> 8, 0..2^31-1
  - zcr           : 8-bit unsigned, count of sign-bit changes over the 256-sample frame
  - zema_q8       : 17-bit unsigned Q8 (0..255*256), EMA of zcr with shift 6
  - eema_q8       : 40-bit unsigned Q8 (0..(2^31-1)*256), EMA of energy with shift 6
  - eema          : eema_q8 >> 8 (31-bit unsigned)
  - steady        : |energy - eema| <= (eema >> mod_shift)   (integer, mod_shift=3 -> 1/8)
  - music_like    : (zema_q8 > zcr_max * 256) and steady
  - FSM           : same hysteresis/confirmation structure as the Phase 3 PCM VAD:
                    LISTENING onset requires energy >= onset_thresh and not music_like;
                    SPEECH quiet requires energy < offset_thresh or music_like;
                    ONSET_FRAMES / OFFSET_FRAMES consecutive frames confirm transitions.

The arithmetic uses Python ints with explicit range assertions; it is deterministic and
bit-exact with the documented fixed-point semantics (no floating point).
"""
from __future__ import annotations

from dataclasses import dataclass

FRAME_LEN = 256
SHIFT = 8
ENERGY_MAX = (1 << 31) - 1
ZCR_MAX_BITS = 8


@dataclass(frozen=True)
class CandidateFrameResult:
    index: int
    energy: int
    zcr: int
    zema_q8: int
    eema_q8: int
    music_like: bool
    frame_valid: bool
    speech_active: bool
    speech_start: bool
    speech_end: bool


class CandidateVad:
    LISTENING = 0
    SPEECH = 1

    def __init__(self, onset_thresh: int = 1_000_000, offset_thresh: int = 250_000,
                 zcr_max: int = 122, mod_shift: int = 3, ema_shift: int = 6,
                 onset_frames: int = 3, offset_frames: int = 5) -> None:
        if not (0 <= offset_thresh <= onset_thresh <= ENERGY_MAX):
            raise ValueError("thresholds must satisfy 0 <= offset_thresh <= onset_thresh <= 2^31-1")
        if not (0 <= zcr_max <= 255):
            raise ValueError("zcr_max must be in 0..255")
        if mod_shift < 0 or ema_shift < 1:
            raise ValueError("mod_shift >= 0 and ema_shift >= 1 required")
        if onset_frames < 1 or offset_frames < 1:
            raise ValueError("confirmation counts must be >= 1")
        self.onset_thresh = onset_thresh
        self.offset_thresh = offset_thresh
        self.zcr_max = zcr_max
        self.mod_shift = mod_shift
        self.ema_shift = ema_shift
        self.onset_frames = onset_frames
        self.offset_frames = offset_frames

        self._state = self.LISTENING
        self._onset_cnt = 0
        self._quiet_cnt = 0
        self._frame_index = 0
        self._zema_q8: int | None = None
        self._eema_q8: int | None = None

    @staticmethod
    def _zcr(frame: list[int]) -> int:
        count = 0
        prev = frame[0] < 0
        for s in frame[1:]:
            cur = s < 0
            if cur != prev:
                count += 1
            prev = cur
        return count

    def process_frame(self, frame: list[int]) -> CandidateFrameResult:
        if len(frame) != FRAME_LEN:
            raise ValueError(f"frame must contain exactly {FRAME_LEN} samples")
        acc = 0
        for s in frame:
            if s < -32768 or s > 32767:
                raise ValueError("sample outside signed 16-bit range")
            acc += s * s
        energy = acc >> SHIFT
        assert energy <= ENERGY_MAX
        zcr = self._zcr(frame)
        assert 0 <= zcr <= 255

        zcr_q8 = zcr << 8
        energy_q8 = energy << 8
        if self._zema_q8 is None:
            self._zema_q8 = zcr_q8
            self._eema_q8 = energy_q8
        else:
            self._zema_q8 += (zcr_q8 - self._zema_q8) >> self.ema_shift
            self._eema_q8 += (energy_q8 - self._eema_q8) >> self.ema_shift
        assert 0 <= self._zema_q8 <= 255 * 256
        assert 0 <= self._eema_q8 <= ENERGY_MAX * 256

        eema = self._eema_q8 >> 8
        steady = abs(energy - eema) <= (eema >> self.mod_shift)
        music_like = (self._zema_q8 > (self.zcr_max << 8)) and steady

        start = end = False
        if self._state == self.LISTENING:
            if energy >= self.onset_thresh and not music_like:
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
            if energy < self.offset_thresh or music_like:
                if self._quiet_cnt == self.offset_frames - 1:
                    self._onset_cnt = 0
                    self._quiet_cnt = 0
                    self._state = self.LISTENING
                    end = True
                else:
                    self._quiet_cnt += 1
            else:
                self._quiet_cnt = 0

        result = CandidateFrameResult(
            index=self._frame_index, energy=energy, zcr=zcr,
            zema_q8=self._zema_q8, eema_q8=self._eema_q8,
            music_like=music_like, frame_valid=True,
            speech_active=(self._state == self.SPEECH),
            speech_start=start, speech_end=end)
        self._frame_index += 1
        return result

    def run(self, samples: list[int]) -> list[CandidateFrameResult]:
        out = []
        for i in range(0, len(samples) - FRAME_LEN + 1, FRAME_LEN):
            out.append(self.process_frame(samples[i:i + FRAME_LEN]))
        return out
