"""Bit-exact integer golden model of the R2 VAD candidate (Phase 10B.9 spec).

R2 = M3H16RC8: adaptive background floor (window min-tracker) + hysteresis FSM with explicit
HANG hangover and two-stage RELEASING release-confirm. This file is written from the Phase 10B.9
specification (docs/phase-10b.9-r2-algorithm-spec.md) with EXPLICIT fixed-point widths; it is the
bit-exact reference that the future RTL must match. It imports nothing from the research code
(analysis/benchmark/cand10b8_models.py kept untouched as the 10B.8 exploration record; equivalence
between the two is asserted by tests/test_r2_bitexact.py).

Fixed-point contract (all values unsigned unless stated):
    frame energy   E : 31 bits, E = (sum x_i^2) >> 8, range [0, 2^30]
    floor          F : 31 bits = k-th smallest energy (multiset, duplicates counted), k=min_kth=8
    floor_q8       : 39 bits = F << 8
    thr_on         : 33 bits = max(F*4, 1_000_000)   (k_on_q8=1024 == 4.0 -> exact shift <<2)
    thr_quiet      : 32-bit intermediate F*2, CLAMPED to [250_000, 16_000_000] -> 24 bits after clamp
    window W       : 128 energy slots (31 bits each)
    counters       : c_on 2b (0..3), hang_cnt 5b (0..16), c_rel 4b (0..8)
State encoding 3 bits: LISTENING=0 ACTIVE=1 HANG=2 RELEASED=3 RELEASING=4

Per-frame ORDER (normative, must not be reordered):
    (1) rise gate inert (rho=0 for R2)
    (2) append E to window; if len > W evict oldest; if len > k set F = kth-of-multiset else F keeps
        its current value (initial F = onset_t_abs = 1_000_000)  [warm-up frames 1..8]
    (3) compute thr_on, thr_quiet FROM the just-updated F
    (4) decrement refractory (R2: R=0 -> always 0, kept for structural parity)
    (5) state transition using E, thr_on, thr_quiet and the counters
active output = state in {ACTIVE, HANG}. RELEASING is NOT active (audio gate closes at the first
RELEASING frame and may be cancelled back to ACTIVE without onset confirmation).

No Python unlimited-precision arithmetic is relied on: every store passes through an explicit
mask helper so a hypothetical RTL width overflow would appear here as a mismatch, not silently.
"""
from __future__ import annotations

from dataclasses import dataclass

# ---------------- state encoding ----------------
LISTENING = 0
ACTIVE = 1
HANG = 2
RELEASED = 3
RELEASING = 4

# ---------------- width constants (from fixed-point spec) ----------------
ENERGY_BITS = 31
FLOOR_BITS = 31
THR_ON_BITS = 33
THR_QUIET_BITS = 32
FRAME_IDX_BITS = 32


def _mask(v: int, bits: int) -> int:
    if v < 0:
        raise ValueError(f"negative value {v} in unsigned field of {bits} bits")
    m = (1 << bits) - 1
    if v > m:
        raise OverflowError(f"value {v} exceeds {bits}-bit unsigned range")
    return v & m


@dataclass(frozen=True)
class R2Params:
    frame_len: int = 256               # samples/frame (16 ms @16 kHz), power of two
    sample_bits: int = 16              # signed PCM width
    energy_shift: int = 8              # >> log2(256)
    onset_t_abs: int = 1_000_000       # thr_on lower clamp & floor initial
    sus_t_abs: int = 250_000           # thr_quiet lower clamp
    sus_t_max: int = 16_000_000        # thr_quiet upper clamp
    k_on_shift: int = 2                # thr_on = F << 2   (k_on_q8=1024)
    k_sus_shift: int = 1               # thr_quiet pre = F << 1 (k_sus_q8=512)
    min_window: int = 128              # W
    min_kth: int = 8                   # k: floor = (k+1)-th smallest (0-based index k)
    onset_frames: int = 3
    hangover_frames: int = 16
    release_confirm: int = 8
    refractory_frames: int = 0         # R2: disabled (kept structural)

    @classmethod
    def from_config(cls, cd: dict) -> "R2Params":
        """Build from a Phase 10B.8 Cfg8 dict, FAILING on any value outside the R2 spec."""
        want = dict(floor_mode=1, hangover_enable=1, release_evidence=0, rho_q6=0,
                    refractory_frames=0, offset_frames=5, rise_hist=4, onset_frames=3,
                    hangover_frames=16, release_confirm=8, min_window=128, min_kth=8,
                    k_on_q8=1024, k_sus_q8=512, onset_t_abs=1_000_000, sus_t_abs=250_000,
                    sus_t_max=16_000_000)
        for k, v in want.items():
            if cd.get(k) != v:
                raise ValueError(f"config field {k}={cd.get(k)!r} violates R2 spec ({v!r})")
        return cls()


class R2Vad:
    def __init__(self, p: R2Params | None = None):
        self.p = p or R2Params()
        self.state = LISTENING
        self.floor = self.p.onset_t_abs          # warm-up floor (frames 1..min_kth)
        self.thr_on = _mask(max(self.floor << self.p.k_on_shift, self.p.onset_t_abs), THR_ON_BITS)
        pre = _mask(self.floor << self.p.k_sus_shift, THR_QUIET_BITS)
        self.thr_quiet = _mask(min(max(pre, self.p.sus_t_abs), self.p.sus_t_max), ENERGY_BITS)
        self.win: list[int] = []                  # ring, index 0 = oldest
        self.c_on = 0
        self.hang_cnt = 0
        self.c_rel = 0
        self.refr = 0
        self.frame_index = 0

    # ---- floor (window multiset k-th smallest) ----
    def _floor_update(self, e: int) -> None:
        p = self.p
        self.win.append(e)
        if len(self.win) > p.min_window:
            self.win.pop(0)                        # evict oldest AFTER append (ring order)
        if len(self.win) > p.min_kth:
            self.floor = _mask(sorted(self.win)[p.min_kth], FLOOR_BITS)

    def _thrs(self) -> None:
        p = self.p
        t_on = _mask(self.floor << p.k_on_shift, THR_ON_BITS)
        self.thr_on = _mask(max(t_on, p.onset_t_abs), THR_ON_BITS)
        t_q = _mask(self.floor << p.k_sus_shift, THR_QUIET_BITS)
        self.thr_quiet = _mask(min(max(t_q, p.sus_t_abs), p.sus_t_max), ENERGY_BITS)

    def process_frame(self, energy: int) -> dict:
        p = self.p
        e = _mask(energy, ENERGY_BITS)
        prev = self.state
        # (2) floor then (3) thresholds
        self._floor_update(e)
        self._thrs()
        # (4) refractory countdown (pre-decrement before RELEASED gating check)
        if self.refr > 0:
            self.refr -= 1
        quiet = e < self.thr_quiet
        onset_hit = e >= self.thr_on
        reason = ""
        # (5) FSM
        if self.state in (LISTENING, RELEASED):
            if self.state == RELEASED and self.refr > 0:
                reason = "refractory"
                self.c_on = 0
            elif onset_hit:
                self.c_on += 1
                if self.c_on >= p.onset_frames:
                    self.state = ACTIVE
                    self.c_on = 0
                    reason = "onset"
                else:
                    reason = "onset-pending"
            else:
                self.c_on = 0
                reason = "idle"
        elif self.state == ACTIVE:
            if quiet:
                self.state = HANG
                self.hang_cnt = p.hangover_frames
                reason = "hang-enter"
            else:
                reason = "keep"
        elif self.state == HANG:
            self.hang_cnt -= 1
            if not quiet:
                self.state = ACTIVE
                reason = "hang-recover"
            elif self.hang_cnt <= 0:
                if p.release_confirm:
                    self.state = RELEASING
                    self.c_rel = p.release_confirm
                    reason = "release-pending"
                else:
                    self.state = RELEASED
                    self.refr = p.refractory_frames
                    reason = "release"
            else:
                reason = "hang"
        else:  # RELEASING
            if not quiet:
                self.state = ACTIVE
                self.c_rel = 0
                reason = "release-cancel"
            else:
                self.c_rel -= 1
                if self.c_rel <= 0:
                    self.state = RELEASED
                    self.refr = p.refractory_frames
                    reason = "release"
                else:
                    reason = "release-pending"

        active = 1 if self.state in (ACTIVE, HANG) else 0
        prev_active = 1 if prev in (ACTIVE, HANG) else 0
        start = 1 if (active and not prev_active) else 0
        end = 1 if (prev_active and not active) else 0
        out = {"frame": _mask(self.frame_index, FRAME_IDX_BITS), "state": self.state,
               "prev": prev, "reason": reason, "active": active,
               "speech_start": start, "speech_end": end,
               "floor": self.floor, "thr_on": self.thr_on, "thr_quiet": self.thr_quiet,
               "hang_cnt": self.hang_cnt, "c_rel": self.c_rel, "c_on": self.c_on}
        self.frame_index = (self.frame_index + 1) & ((1 << FRAME_IDX_BITS) - 1)
        return out


class EnergyAccum:
    """39-bit accumulator datapath (identical widths to frozen baseline rtl/pcm_vad.sv)."""

    ACC_BITS = 39

    def __init__(self, p: R2Params | None = None):
        self.p = p or R2Params()
        self.acc = 0
        self.idx = 0

    def push(self, sample: int, valid: bool = True):
        if not valid:
            return None
        s = sample
        if s < -(1 << (self.p.sample_bits - 1)) or s > (1 << (self.p.sample_bits - 1)) - 1:
            raise ValueError(f"sample {s} outside signed {self.p.sample_bits}-bit range")
        x2 = _mask(s * s, 31)                       # |x|<=2^15 -> x^2<=2^30
        self.acc = _mask(self.acc + x2, self.ACC_BITS)
        self.idx += 1
        if self.idx != self.p.frame_len:
            return None
        e = self.acc >> self.p.energy_shift          # 39 -> 31 bits, truncating (non-negative)
        self.acc = 0
        self.idx = 0
        return _mask(e, ENERGY_BITS)
