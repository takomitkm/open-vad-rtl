"""Phase 10B.7 §4/§5 — independent research candidate models (RM-cand-v2).

Pure research code. The frozen baseline (model/pcm_vad_model.py) and frozen advanced
(model/candidate_vad.py) are NEVER imported or modified here; the runner evaluates them side by
side through their own frozen drivers. Every model is deterministic, integer-only, streaming
(per-frame, O(1) state) and records a transition log so any recording's full state trajectory
can be reconstructed. Python >> is arithmetic (floor) for negative values; all shifted operands
here are non-negative by construction, so results equal RTL >>> semantics (checked in tests).

Threshold vocabulary (single source of truth):
  thr_on    = onset evidence threshold:
                adaptive_floor: max(onset_t_abs, (floor*k_on_q8)>>16)
                static:         onset_t_abs
  thr_quiet = below this, a frame counts toward release (above = keep):
                adaptive_floor: max(sus_t_abs, min((floor*k_sus_q8)>>16, sus_t_max))
                static:         sus_t_abs
  The frozen baseline is the exact static special case:
                adaptive_floor=0, hangover_enable=0, onset_t_abs=1_000_000, sus_t_abs=250_000,
                onset_frames=3, offset_frames=5, refractory=0, mod_gate=0   (== PcmVadModel;
                equivalence asserted in test_cand10b7_models.py against the frozen model).

Mechanisms:
  M1 adaptive_floor: state-aware floor (fast fall tau~8f; rise tau 8 s idle / 32 s active) so
     onset/quiet thresholds track background level instead of one absolute number.
  M2 dual criteria: onset (k_on=4x floor) vs sustain (k_sus=2x floor) — entered strictly, kept
     weakly. Without M1 this collapses to the static pair already swept in Phase 10B.6.
  M3 hangover/release: ACTIVE -> first quiet frame -> HANG for hangover_frames (speech pauses
     absorbed, anti-fragmentation) -> RELEASED; hangover_enable=0 reproduces the baseline
     consecutive-quiet counter (offset_frames). refractory_frames optionally ignores onsets for N
     frames after a release (anti re-latch; default 0 = ablation-able).
  M4 modulation gate: mod_frac over last mod_window frames of (exc = E - floor) exceeding
     2*exc_ema; onset requires mod_frac >= mod_thr_pct. Uses TEMPORAL structure (speech syllabic
     vs quasi-continuous loud music) — NOT the rejected high-ZCR premise. ZCR recorded passively.

States: LISTENING(0) ACTIVE(1) HANG(2) RELEASED(3). active output = state in {ACTIVE, HANG}.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class CandCfg:
    adaptive_floor: int = 1            # M1 on/off
    hangover_enable: int = 1           # M3 on/off (0 = baseline-style consecutive quiet)
    # floor dynamics (M1)
    floor_fast_shift: int = 3          # fall tau ~8 frames
    floor_slow_shift: int = 9          # rise tau ~512 frames (8 s) while idle
    floor_active_shift: int = 11       # rise/fall tau ~2048 frames (32 s) while active
    k_on_q8: int = 1024                # onset  = 4.0x floor
    k_sus_q8: int = 512                # sustain = 2.0x floor
    onset_t_abs: int = 1_000_000       # static onset threshold / adaptive lower clamp
    sus_t_abs: int = 65_536            # static quiet threshold / adaptive lower clamp
    sus_t_max: int = 16_000_000        # adaptive quiet-threshold ceiling (latch bound ~speech p95)
    floor_init: int = 0                # initial floor (0 -> sus_t_abs)
    # counters (M2/M3)
    onset_frames: int = 3
    offset_frames: int = 5             # only when hangover_enable=0
    hangover_frames: int = 16          # 256 ms
    refractory_frames: int = 0
    # modulation (M4)
    mod_gate: int = 0
    mod_window: int = 32
    mod_thr_pct: int = 19              # >= ~6/32 frames modulated
    zcr_gate_max: int = 255            # ZCR passive-record only; never gates (10B.5/6 rejection)


LISTENING, ACTIVE, HANG, RELEASED = 0, 1, 2, 3


class CandVad:
    def __init__(self, cfg: CandCfg, frame_len: int = 256, shift: int = 8):
        c = cfg
        if min(c.floor_fast_shift, c.floor_slow_shift, c.floor_active_shift) < 1:
            raise ValueError("floor shifts >= 1")
        if c.onset_frames < 1 or c.offset_frames < 1 or c.hangover_frames < 0 \
                or c.refractory_frames < 0:
            raise ValueError("counter domain")
        if not (1 <= c.mod_window <= 63):
            raise ValueError("mod_window 1..63")
        if c.k_sus_q8 > c.k_on_q8:
            raise ValueError("sustain multiple <= onset multiple")
        if c.sus_t_abs > c.onset_t_abs or c.sus_t_max < c.sus_t_abs:
            raise ValueError("threshold ordering")
        self.cfg = c
        self.state = LISTENING
        self.floor_q8 = (c.floor_init if c.floor_init > 0 else c.sus_t_abs) << 8
        self.c_on = 0
        self.c_quiet = 0
        self.hang_cnt = 0
        self.refr = 0
        self.exc_ema_q8 = 0
        self.mod_hist = 0
        self.frame_index = 0

    # ---- thresholds (single source of truth) ----
    def _thr_on(self) -> int:
        c = self.cfg
        if not c.adaptive_floor:
            return c.onset_t_abs
        t = (self.floor_q8 * c.k_on_q8) >> 16
        return t if t > c.onset_t_abs else c.onset_t_abs

    def _thr_quiet(self) -> int:
        c = self.cfg
        if not c.adaptive_floor:
            return c.sus_t_abs
        t = (self.floor_q8 * c.k_sus_q8) >> 16
        if t > c.sus_t_max:
            t = c.sus_t_max
        return t if t > c.sus_t_abs else c.sus_t_abs

    def _floor_update(self, e: int) -> None:
        c = self.cfg
        if not c.adaptive_floor:
            return
        target = e << 8
        diff = target - self.floor_q8
        in_active = self.state in (ACTIVE, HANG)
        if in_active:
            shift = c.floor_active_shift
        elif diff < 0:
            shift = c.floor_fast_shift
        else:
            shift = c.floor_slow_shift
        self.floor_q8 += diff >> shift
        if self.floor_q8 < c.sus_t_abs << 8:
            self.floor_q8 = c.sus_t_abs << 8
        if self.floor_q8 > c.sus_t_max << 8:
            self.floor_q8 = c.sus_t_max << 8

    def process(self, energy: int, zcr: int = 0) -> dict:
        c = self.cfg
        exc = energy - (self.floor_q8 >> 8)
        if exc < 0:
            exc = 0
        hi = exc > ((self.exc_ema_q8 >> 8) << 1)
        self.exc_ema_q8 += ((exc << 8) - self.exc_ema_q8) >> 6      # tau ~64 frames
        self.mod_hist = ((self.mod_hist << 1) | (1 if hi else 0)) & ((1 << c.mod_window) - 1)
        mod_pct = bin(self.mod_hist).count("1") * 100 // c.mod_window
        mod_ok = (mod_pct >= c.mod_thr_pct) or not c.mod_gate

        prev = self.state
        reason = ""
        if self.refr > 0:
            self.refr -= 1

        if self.state in (LISTENING, RELEASED):
            if self.state == RELEASED and self.refr > 0:
                reason = "refractory"
                self.c_on = 0
            elif energy >= self._thr_on() and mod_ok:
                self.c_on += 1
                if self.c_on >= c.onset_frames:
                    self.state = ACTIVE
                    self.c_on = 0
                    self.c_quiet = 0
                    reason = "onset"
                else:
                    reason = "onset-pending"
            else:
                self.c_on = 0
                reason = "idle"
            self._floor_update(energy)
        elif self.state == ACTIVE:
            quiet = energy < self._thr_quiet()
            if not quiet:
                self.c_quiet = 0
                reason = "keep"
            elif c.hangover_enable:
                self.state = HANG
                self.hang_cnt = c.hangover_frames
                reason = "hang-enter"
            else:
                self.c_quiet += 1
                if self.c_quiet >= c.offset_frames:
                    self.state = LISTENING
                    self.c_quiet = 0
                    self.refr = c.refractory_frames
                    reason = "release"
                else:
                    reason = "quiet-pending"
            self._floor_update(energy)
        else:  # HANG
            self.hang_cnt -= 1
            quiet = energy < self._thr_quiet()
            if not quiet:
                self.state = ACTIVE
                self.c_quiet = 0
                reason = "hang-recover"
            elif self.hang_cnt <= 0:
                self.state = RELEASED
                self.refr = c.refractory_frames
                self.c_quiet = 0
                reason = "release"
            else:
                reason = "hang"
            self._floor_update(energy)

        rec = {"frame": self.frame_index, "state": self.state, "prev": prev, "reason": reason,
               "active": 1 if self.state in (ACTIVE, HANG) else 0,
               "thr_on": self._thr_on(), "thr_quiet": self._thr_quiet(),
               "floor": self.floor_q8 >> 8, "exc": exc, "mod_pct": mod_pct,
               "energy": energy, "zcr": zcr}
        self.frame_index += 1
        return rec

    def cfg_dict(self) -> dict:
        return asdict(self.cfg)
