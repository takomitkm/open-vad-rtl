"""Phase 10B.8 — refined candidate models (cand10b8; integer streaming; deterministic).

v2 additions per spec §2/§3: floor update-reason recording (fupd), two-stage release
(RELEASING state, release_confirm frames), release evidence selection (quiet<thr_quiet vs
below-onset <thr_on). Static guard path (floor_mode=0, hangover_enable=0) is UNCHANGED and still
== frozen PcmVadModel.

FLOOR (M1 refinement vs the 10B.7 ratchet/churn):
  mode 0 abs         : no floor (static special case == frozen baseline)
  mode 1 min-tracker : floor = k-th lowest of trailing W energies (W<=255, k>=1 -> window-bounded
                       robust-low; cannot be ratcheted beyond the window; immune to outliers)
  mode 2 asym-frozen : EMA, rise slow (state-aware tau), FALL FROZEN while ACTIVE/HANG
                       (speech-internal dips cannot drag floor down -> no post-speech collapse)
  mode 3 gated       : EMA updated ONLY when E < thr_on (credible-background gate); frozen during
                       loud content; recovers when background quiets
RISE GATE (second onset evidence): onset additionally requires
      E * 256 >= median(pre-run history of RH frames, excluding the OF-1 confirmation frames)
                 * rise_mul_q8       (rise_mul_q8 = 256*exp(rho), precomputed at init)
FSM: LISTENING -(onset x OF)-> ACTIVE -(quiet evidence)-> HANG(H) [hangover_enable=1]
     or consecutive-quiet OF-style [hangover_enable=0] -> (optional RELEASING: RC consecutive
     quiet frames confirm, loud frame returns ACTIVE) -> RELEASED (+ refractory R).
     quiet evidence: release_evidence=0 -> E < thr_quiet ; =1 -> E < thr_on (dual-asymmetry).
active output = state in {ACTIVE, HANG}. RELEASING outputs active=0 (release committed, pending
confirmation of NON-reentry).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

LISTENING, ACTIVE, HANG, RELEASED, RELEASING = 0, 1, 2, 3, 4


@dataclass(frozen=True)
class Cfg8:
    floor_mode: int = 1                # 0 abs | 1 min-tracker | 2 asym-frozen-fall | 3 gated
    min_window: int = 128
    min_kth: int = 8
    floor_fast_shift: int = 3
    floor_slow_shift: int = 9
    floor_active_shift: int = 11
    k_on_q8: int = 1024
    k_sus_q8: int = 512
    onset_t_abs: int = 1_000_000
    sus_t_abs: int = 65_536
    sus_t_max: int = 16_000_000
    rho_q6: int = 0                    # rise evidence (1/64 nat; 0 = off)
    rise_hist: int = 4
    onset_frames: int = 3
    hangover_enable: int = 1
    hangover_frames: int = 16
    offset_frames: int = 5             # only when hangover_enable=0
    release_confirm: int = 0           # RC frames in RELEASING (0 = none; needs hangover_enable=1)
    release_evidence: int = 0          # 0: E<thr_quiet ; 1: E<thr_on counts as quiet
    refractory_frames: int = 0


class Vad8:
    def __init__(self, cfg: Cfg8):
        c = cfg
        if c.floor_mode not in (0, 1, 2, 3):
            raise ValueError("floor_mode")
        if not (2 <= c.rise_hist <= 8):
            raise ValueError("rise_hist")
        if not (1 <= c.min_kth < c.min_window <= 255):
            raise ValueError("min_window/min_kth domain")
        if c.onset_frames < 1 or c.offset_frames < 1 or c.hangover_frames < 0 \
                or c.refractory_frames < 0 or c.release_confirm < 0:
            raise ValueError("counter domain")
        if c.release_confirm and not c.hangover_enable:
            raise ValueError("release_confirm requires hangover_enable")
        if c.k_sus_q8 > c.k_on_q8:
            raise ValueError("sustain multiple <= onset multiple")
        if c.sus_t_abs > c.onset_t_abs or c.sus_t_max < c.sus_t_abs:
            raise ValueError("threshold ordering")
        if c.rho_q6 < 0:
            raise ValueError("rho_q6 >= 0")
        if c.release_evidence not in (0, 1):
            raise ValueError("release_evidence")
        self.cfg = c
        self.rise_mul_q8 = int(round(256 * math.exp(c.rho_q6 / 64.0))) if c.rho_q6 > 0 else 0
        self.state = LISTENING
        self.floor_q8 = c.onset_t_abs << 8
        self.hist: list[int] = []
        self.rbuf: list[int] = []
        self.c_on = 0
        self.c_quiet = 0
        self.c_rel = 0
        self.hang_cnt = 0
        self.refr = 0
        self.thr_on = c.onset_t_abs
        self.thr_quiet = c.sus_t_abs
        self._fupd = "off"
        self.frame_index = 0

    # ---------------- floor ----------------
    def _update_floor(self, energy: int) -> None:
        c = self.cfg
        if c.floor_mode == 0:
            self._fupd = "off"
            return
        if c.floor_mode == 1:
            self.hist.append(energy)
            if len(self.hist) > c.min_window:
                self.hist.pop(0)
            if len(self.hist) > c.min_kth:
                self.floor_q8 = sorted(self.hist)[c.min_kth] << 8
                self._fupd = "minwin"
            else:
                self._fupd = "minwin-fill"
            return
        diff = (energy << 8) - self.floor_q8
        in_active = self.state in (ACTIVE, HANG)
        self._fupd = "frozen-active"
        if c.floor_mode == 2:
            if diff < 0:
                if not in_active:                       # fall frozen while active/hang
                    self.floor_q8 += diff >> c.floor_fast_shift
                    self._fupd = "fall"
            else:
                # rise always flows: slow while active (bounded), slower while idle
                shift = c.floor_active_shift if in_active else c.floor_slow_shift
                self.floor_q8 += diff >> shift
                self._fupd = "rise-slow-active" if in_active else "rise"
        else:  # mode 3 gated
            if energy < self.thr_on:
                if diff < 0:
                    self.floor_q8 += diff >> c.floor_fast_shift
                    self._fupd = "gated-fall"
                else:
                    self.floor_q8 += diff >> c.floor_slow_shift
                    self._fupd = "gated-rise"
            else:
                self._fupd = "gated-frozen"
        lo, hi = c.sus_t_abs << 8, c.sus_t_max << 8
        if self.floor_q8 < lo:
            self.floor_q8 = lo
            self._fupd += "|clamplo"
        elif self.floor_q8 > hi:
            self.floor_q8 = hi
            self._fupd += "|clampi"

    def _compute_thrs(self) -> None:
        c = self.cfg
        if c.floor_mode == 0:
            self.thr_on, self.thr_quiet = c.onset_t_abs, c.sus_t_abs
            return
        t_on = (self.floor_q8 * c.k_on_q8) >> 16
        self.thr_on = t_on if t_on > c.onset_t_abs else c.onset_t_abs
        t_q = (self.floor_q8 * c.k_sus_q8) >> 16
        if t_q > c.sus_t_max:
            t_q = c.sus_t_max
        self.thr_quiet = t_q if t_q > c.sus_t_abs else c.sus_t_abs

    def _rise_ok(self, energy: int) -> bool:
        c = self.cfg
        if not c.rho_q6:
            self.rbuf.append(energy)
            if len(self.rbuf) > c.rise_hist + c.onset_frames - 1:
                self.rbuf.pop(0)
            return True
        need = c.rise_hist + c.onset_frames - 1
        if len(self.rbuf) < need:
            ok = False
        else:
            s = sorted(self.rbuf[:c.rise_hist])
            med = s[len(s) // 2]
            ok = energy * 256 >= med * self.rise_mul_q8
        self.rbuf.append(energy)
        if len(self.rbuf) > need:
            self.rbuf.pop(0)
        return ok

    # ---------------- FSM ----------------
    def _quiet_now(self, energy: int) -> bool:
        c = self.cfg
        if c.release_evidence == 1:
            return energy < self.thr_on
        return energy < self.thr_quiet

    def process(self, energy: int, zcr: int = 0) -> dict:
        c = self.cfg
        rise_ok = self._rise_ok(energy)
        self._update_floor(energy)
        self._compute_thrs()

        prev = self.state
        reason = ""
        if self.refr > 0:
            self.refr -= 1
        onset_evidence = (energy >= self.thr_on) and rise_ok

        if self.state in (LISTENING, RELEASED):
            if self.state == RELEASED and self.refr > 0:
                reason = "refractory"
                self.c_on = 0
            elif onset_evidence:
                self.c_on += 1
                if self.c_on >= c.onset_frames:
                    self.state = ACTIVE
                    self.c_on = self.c_quiet = 0
                    reason = "onset"
                else:
                    reason = "onset-pending"
            else:
                self.c_on = 0
                reason = "idle"
        elif self.state == ACTIVE:
            if self._quiet_now(energy):
                if c.hangover_enable:
                    self.state = HANG
                    self.hang_cnt = c.hangover_frames
                    reason = "hang-enter"
                else:
                    self.c_quiet += 1
                    if self.c_quiet >= c.offset_frames:
                        self.state = RELEASED
                        self.c_quiet = 0
                        self.refr = c.refractory_frames
                        reason = "release"
                    else:
                        reason = "quiet-pending"
            else:
                self.c_quiet = 0
                reason = "keep"
        elif self.state == HANG:
            self.hang_cnt -= 1
            if not self._quiet_now(energy):
                self.state = ACTIVE
                self.c_quiet = 0
                reason = "hang-recover"
            elif self.hang_cnt <= 0:
                if c.release_confirm:
                    self.state = RELEASING
                    self.c_rel = c.release_confirm
                    reason = "release-pending"
                else:
                    self.state = RELEASED
                    self.refr = c.refractory_frames
                    reason = "release"
            else:
                reason = "hang"
        else:  # RELEASING
            if not self._quiet_now(energy):
                self.state = ACTIVE          # re-engage without full onset confirmation
                self.c_rel = 0
                reason = "release-cancel"
            else:
                self.c_rel -= 1
                if self.c_rel <= 0:
                    self.state = RELEASED
                    self.refr = c.refractory_frames
                    reason = "release"
                else:
                    reason = "release-pending"

        active = self.state in (ACTIVE, HANG)
        rec = {"frame": self.frame_index, "state": self.state, "prev": prev, "reason": reason,
               "active": 1 if active else 0, "thr_on": self.thr_on, "thr_quiet": self.thr_quiet,
               "floor": self.floor_q8 >> 8, "fupd": self._fupd, "rise_ok": 1 if rise_ok else 0,
               "energy": energy, "zcr": zcr}
        self.frame_index += 1
        return rec

    def cfg_dict(self) -> dict:
        return asdict(self.cfg)
