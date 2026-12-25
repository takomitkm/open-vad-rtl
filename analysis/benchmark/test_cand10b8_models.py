#!/usr/bin/env python3
"""Phase 10B.8 — unit tests for cand10b8_models.Vad8 (hand-computed, deterministic).

Covers: static equivalence == frozen PcmVadModel (guard used by the runner), domain validation,
determinism, rise-gate integer semantics (blocks slow ramps, passes bursts), mode-1 window
boundedness, mode-2 fall-freeze, mode-3 credible-background gating.

Run: tools/venv/bin/python analysis/benchmark/test_cand10b8_models.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "model"))
from cand10b8_models import ACTIVE, RELEASED, Cfg8, Vad8
from pcm_vad_model import PcmVadModel

FAIL = 0


def check(name, cond, detail=""):
    global FAIL
    if not cond:
        FAIL += 1
        print(f"FAIL {name} {detail}")
    else:
        print(f"OK   {name}")


def feed(v, seq):
    return [v.process(e) for e in seq]


def main() -> int:
    # ---- 1. static equivalence == frozen model ----
    static = Cfg8(floor_mode=0, rho_q6=0, hangover_enable=0, onset_t_abs=1_000_000,
                  sus_t_abs=250_000, onset_frames=3, offset_frames=5)
    import random
    rng = random.Random(3)
    streams = {
        "random": [rng.randrange(0, 2**31 - 1) for _ in range(500)],
        "steps": [0] * 40 + [999_999] * 2 + [1_000_000] * 20 + [249_999] * 4 + [250_000] * 1
                 + [249_999] * 40 + [2_000_000] * 10,
        "boundary": [1_000_000, 999_999] * 6 + [1_000_000] * 3 + [250_000, 249_999] * 3
                    + [249_999] * 5 + [7] * 20,
    }
    for nm, seq in streams.items():
        v = Vad8(static)
        m = PcmVadModel(frame_len=256, onset_thresh=1_000_000, offset_thresh=250_000)
        fast = [r["active"] for r in feed(v, seq)]
        slow = [1 if m._decide(int(e)).speech_active else 0 for e in seq]
        check(f"1 static==frozen ({nm})", fast == slow)

    # ---- 2. domain validation ----
    errs = 0
    for bad in (Cfg8(floor_mode=4), Cfg8(min_window=1), Cfg8(min_window=256),
                Cfg8(rise_hist=1), Cfg8(k_sus_q8=2000, k_on_q8=1024),
                Cfg8(sus_t_abs=2_000_000, onset_t_abs=1_000_000), Cfg8(rho_q6=-1, floor_mode=1)):
        try:
            Vad8(bad)
            errs += 1
        except ValueError:
            pass
    check("2 domain validation", errs == 0, f"{errs} bad cfgs accepted")

    # ---- 3. determinism (mode 1+3, rise on) ----
    seq = [rng.randrange(0, 40_000_000) for _ in range(300)]
    for fm in (1, 2, 3):
        t1 = [(r["state"], r["active"], r["reason"], r["floor"], r["thr_on"])
              for r in feed(Vad8(Cfg8(floor_mode=fm, rho_q6=64)), seq)]
        t2 = [(r["state"], r["active"], r["reason"], r["floor"], r["thr_on"])
              for r in feed(Vad8(Cfg8(floor_mode=fm, rho_q6=64)), seq)]
        check(f"3 determinism mode{fm}", t1 == t2)

    # ---- 4. rise gate semantics (mode 0 so only the gate differs from baseline) ----
    # slow exponential ramp 300k -> 1.05e6 by +10%/frame over 12 frames, then plateau at 1.1M:
    # every frame's ratio to trailing median ~1.1 < exp(1)=2.72 -> onset NEVER with rho=64.
    ramp = [int(300_000 * (1.1 ** i)) for i in range(12)]
    ramp = [e for e in ramp] + [1_100_000] * 30
    v = Vad8(Cfg8(floor_mode=0, rho_q6=64, onset_t_abs=1_000_000, sus_t_abs=250_000,
                  hangover_enable=0, offset_frames=5))
    recs = feed(v, ramp)
    check("4a rise blocks slow ramp", all(r["active"] == 0 for r in recs[5:]),
          f"first active {next((r['frame'] for r in recs if r['active']), None)}")
    # control without rho: baseline DOES fire on the same ramp (energy passes 1e6, 3 consec)
    v = Vad8(Cfg8(floor_mode=0, rho_q6=0, onset_t_abs=1_000_000, sus_t_abs=250_000,
                  hangover_enable=0, offset_frames=5))
    recs2 = feed(v, ramp)
    check("4b same ramp fires with rho off", any(r["active"] for r in recs2))
    # sharp burst 50k -> 3M: ratio 60 >= 2.72 -> fires (3 consecutive after history full)
    burst = [50_000] * 10 + [3_000_000] * 10
    v = Vad8(Cfg8(floor_mode=0, rho_q6=64, onset_t_abs=1_000_000, sus_t_abs=250_000,
                  hangover_enable=0, offset_frames=5))
    recs3 = feed(v, burst)
    first_on = next((i for i, r in enumerate(recs3) if r["active"]), None)
    check("4c rise passes sharp burst", first_on == 12, f"first_on={first_on}")

    # ---- 5. mode-1 min-tracker boundedness ----
    c1 = Cfg8(floor_mode=1, min_window=32, min_kth=2, rho_q6=0, onset_t_abs=100_000,
              sus_t_abs=50_000, k_on_q8=1024, k_sus_q8=512, hangover_enable=1, hangover_frames=4)
    v = Vad8(c1)
    seq = [9_000_000] * 100                       # 1.6 s of pure loud: everything >= floor
    recs = feed(v, seq)
    floors = [r["floor"] for r in recs[33:]]
    check("5a min-tracker window caps floor at loud level", max(floors) <= 9_000_000
          and min(floors) >= 9_000_000 - 1)       # all-equal window -> floor == 9M exactly
    thr = {r["thr_on"] for r in recs[33:]}
    check("5b thr_on tracks 4x floor", thr == {36_000_000}, f"{thr}")
    # then quiet: after >=32 quiet frames enter the window, floor -> quiet level, thr_on drops
    recs += feed(v, [1_000] * 60)
    check("5c floor recovers within window after quiet",
          recs[-1]["floor"] <= 1_000 and recs[-1]["thr_on"] == 100_000,
          f"floor {recs[-1]['floor']} thr {recs[-1]['thr_on']}")

    # ---- 6. mode-2 fall freeze while active ----
    c2 = Cfg8(floor_mode=2, rho_q6=0, floor_fast_shift=1, floor_slow_shift=9,
              floor_active_shift=9, onset_t_abs=100_000, sus_t_abs=50_000, sus_t_max=16_000_000,
              k_on_q8=256, k_sus_q8=256, hangover_enable=1, hangover_frames=4)
    v = Vad8(c2)
    pre = feed(v, [100_000] * 200)                # idle: floor falls fast toward 100k
    dip = feed(v, [1_000_000] * 10 + [10_000] * 3 + [1_000_000] * 10)   # active w/ deep 3-f dip
    fl_before = pre[-1]["floor"]
    fl_after = dip[-1]["floor"]
    check("6 fall frozen during active dips", fl_after >= fl_before,
          f"floor {fl_before} -> {fl_after}")

    # ---- 7. mode-3 gating: floor frozen while E >= thr_on, resumes under threshold ----
    c3 = Cfg8(floor_mode=3, rho_q6=0, floor_fast_shift=1, floor_slow_shift=1,
              onset_t_abs=1_000_000, sus_t_abs=50_000, sus_t_max=16_000_000,
              k_on_q8=256, k_sus_q8=256, hangover_enable=0, offset_frames=3)
    v = Vad8(c3)                                   # init floor 1M -> thr_on 1M, thr_quiet 1M
    recs = feed(v, [4_000_000] * 50)
    check("7a loud frozen floor", all(r["floor"] == 1_000_000 for r in recs),
          f"{set(r['floor'] for r in recs)}")
    recs += feed(v, [10_000] * 10)                # below thr_on -> updates flow (fast fall)
    check("7b quiet resumes fall", recs[-1]["floor"] < 1_000_000, f"floor {recs[-1]['floor']}")

    # ---- 8. FSM transitions exhaustiveness on a mixed script ----
    v = Vad8(Cfg8(floor_mode=1, rho_q6=32, hangover_frames=8, refractory_frames=4))
    seq = ([200_000] * 20 + [9_000_000] * 40 + [10_000] * 20 + [9_000_000] * 30
           + [10_000] * 120 + [7_000_000] * 20)
    recs = feed(v, seq)
    st = [r["state"] for r in recs]
    reasons = {r["reason"] for r in recs}
    check("8 transitions observed", ACTIVE in st and RELEASED in st
          and {"onset", "hang-enter", "release", "refractory"} <= reasons,
          f"reasons={sorted(reasons)} states={len(set(st))}")
    # refractory actually delays re-onset after release
    frel = st.index(RELEASED)
    fact = next((i for i in range(frel, len(st)) if st[i] == ACTIVE), None)
    check("8b refractory held re-entry", fact is None or (fact - frel) >= 4,
          f"release@{frel} re-active@{fact}")

    # ---- 9. two-stage release (RELEASING) ----
    from cand10b8_models import RELEASING
    c9 = Cfg8(floor_mode=0, rho_q6=0, onset_t_abs=100_000, sus_t_abs=50_000,
              hangover_enable=1, hangover_frames=4, release_confirm=6, refractory_frames=0)
    v = Vad8(c9)
    recs = feed(v, [300_000] * 10 + [10_000] * 12)
    states = [r["state"] for r in recs]
    reasons = [r["reason"] for r in recs]
    check("9a enters RELEASING then release", RELEASING in states and RELEASED in states
          and "release-pending" in reasons and "release-cancel" not in reasons)
    # loud frame back inside RELEASING cancels and returns to ACTIVE without onset wait
    v = Vad8(c9)
    recs = feed(v, [300_000] * 10 + [10_000] * 6 + [300_000] * 2 + [10_000] * 12)
    states = [r["state"] for r in recs]
    reasons = [r["reason"] for r in recs]
    check("9b release-cancel returns active", "release-cancel" in reasons
          and states.count(ACTIVE) >= 2 and RELEASED in states)

    # ---- 10. release_evidence=1 (dual asymmetry: quiet judged against thr_on) ----
    c10 = Cfg8(floor_mode=0, rho_q6=0, onset_t_abs=100_000, sus_t_abs=50_000,
               hangover_enable=1, hangover_frames=4, release_evidence=1, refractory_frames=0)
    v = Vad8(c10)
    recs = feed(v, [300_000] * 10 + [70_000] * 8)      # 70k: >= sus(50k) but < onset(100k)
    states = [r["state"] for r in recs]
    check("10 mid-band frames release under evidence=1", RELEASED in states[10:],
          f"states {set(states[10:])}")
    v = Vad8(Cfg8(floor_mode=0, rho_q6=0, onset_t_abs=100_000, sus_t_abs=50_000,
                  hangover_enable=1, hangover_frames=4, release_evidence=0))
    recs2 = feed(v, [300_000] * 10 + [70_000] * 8)
    check("10b same frames keep under evidence=0",
          all(r["state"] == ACTIVE for r in recs2[10:]))

    print(f"\ntest_cand10b8_models failing= {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
