"""Phase 10B.2 SAMP-1: per-rate evaluation configuration scaffold (documentation only).

These records describe HOW a future 8 kHz evaluation must be parameterized without copying
16 kHz assumptions blindly. NOTHING in this file is used by the current frozen evaluation
(run_benchmark_v2.py uses the hard-coded 16 kHz frozen set below). No RTL/model/algorithm
parameter was changed by its existence.

Field meanings per docs/phase-10b.2-sampling-rate-decision.md. `rate_derived=False` marks a
parameter whose 16 kHz value measured (samp-experiment.json) as approximately transferable;
`requires_revalidation=True` means it may only be frozen after dev-split tuning at that rate.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class EvalRateSpec:
    sr: int
    frame_samples: int                  # RTL FRAME_LEN: sample-count based, rate-safe
    onset_frames: int                   # confirmation in FRAMES; real time = frames*frame_samples/sr*1000 ms
    offset_frames: int
    onset_thresh: int                   # absolute energy LSB^2; margin re-measured per rate
    offset_thresh: int
    zcr_max: int
    zcr_max_rate_derived: bool          # True = value is NOT validated at this rate yet
    ema_shift: int                      # time constant = 2^shift frames -> seconds scales with frame duration
    status: str = "scaffold"            # frozen | scaffold
    notes: dict = field(default_factory=dict)


# Current frozen configuration (as audited/evaluated in Phases 3-10B).
SPEC_16K = EvalRateSpec(
    sr=16000, frame_samples=256, onset_frames=3, offset_frames=5,
    onset_thresh=1_000_000, offset_thresh=250_000,
    zcr_max=122, zcr_max_rate_derived=False,   # tuned at 16 kHz (dev split, Phase 6)
    ema_shift=6, status="frozen",
    notes={
        "frame_ms": 16.0, "onset_confirm_ms": 48.0, "offset_confirm_ms": 80.0,
        "ema_tau_s": 1.024,
    },
)

# 8 kHz scaffold ONLY — do not use for acceptance until revalidated on dev split.
SPEC_8K_START = EvalRateSpec(
    sr=8000, frame_samples=256, onset_frames=3, offset_frames=5,
    onset_thresh=1_000_000, offset_thresh=250_000,
    zcr_max=122, zcr_max_rate_derived=True,
    # ^ measured (samp-experiment.json): naive ×2 (=244) would zero the music gate (0%
    #   music frames above); keeping 122 loses gate margin (music >122 fraction 71.7%->61.2%),
    #   so 122 is a STARTING value that must be re-tuned on an 8 kHz dev split.
    ema_shift=5,
    status="scaffold; requires dev-split revalidation before use",
    notes={
        "frame_ms": 32.0, "onset_confirm_ms": 96.0, "offset_confirm_ms": 160.0,
        "ema_tau_s": 1.024,  # shift 5 keeps ~1 s like 16 kHz shift 6
        "gaps": [
            "no native 8 kHz corpus (decimation-derived only)",
            "thresholds not revalidated on held-out 8 kHz data",
            "product latency spec (max onset/offset ms) undefined",
        ],
    },
)
