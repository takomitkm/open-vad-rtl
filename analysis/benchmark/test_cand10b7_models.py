#!/usr/bin/env python3
"""Phase 10B.7 — behavioural unit tests for cand10b7_models (candidate FSM semantics).

Hand-built energy streams; assertions are by construction:
  silence stays inactive; a loud steady background gets onset but then RELEASES via hangover
  exhaustion and does NOT re-latch while it stays loud; speech-like sustained loud frames stay
  ACTIVE through short pauses (hangover absorb) and release only after a long pause; refractory
  blocks re-onset briefly; modulation gate blocks constant loud background; determinism.

Run: tools/venv/bin/python analysis/benchmark/test_cand10b7_models.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cand10b7_models import ACTIVE, HANG, LISTENING, RELEASED, CandCfg, CandVad

FAIL = 0


def check(name, cond, detail=""):
    global FAIL
    if not cond:
        FAIL += 1
        print(f"FAIL {name} {detail}")
    else:
        print(f"OK   {name}")


def feed(vad, energies):
    return [vad.process(e) for e in energies]


def main() -> int:
    cfg = CandCfg()  # defaults: onset_abs 250k, sus_abs 65k, k_on 4x floor, hang 16, refr 0
    # 1 silence -> never active
    v = CandVad(cfg)
    recs = feed(v, [1_000] * 400)
    check("1 silence inactive", all(r["active"] == 0 for r in recs) and v.state == LISTENING)

    # 2 loud STEADY background ABOVE the initial onset threshold (2M > 4x initial floor 250k=1M):
    #   onset fires (worst case), floor then climbs under sustained loud (active tau ~32 s),
    #   sustain threshold 2*floor passes 2M around frame ~900 -> hangover -> RELEASE, and with
    #   floor >= 500k the onset threshold (4*floor) can never be met again -> no re-latch.
    v = CandVad(cfg)
    recs = feed(v, [2_000_000] * 3000)
    states = [r["state"] for r in recs]
    check("2a steady loud reaches active initially", ACTIVE in states)
    check("2b steady loud releases (floor climb)", RELEASED in states,
          f"first release frame {states.index(RELEASED) if RELEASED in states else None}")
    n_active = sum(1 for r in recs if r["active"])
    check("2c duty bounded + no re-latch", n_active < 0.6 * len(recs)
          and states.count(RELEASED) >= len(recs) - states.index(RELEASED) - 20,
          f"active duty {n_active / len(recs):.3f}")

    # 3 speech-like: loud 40 frames alternating with brief 3-frame pauses (< hangover 16)
    v = CandVad(cfg)
    seq = []
    for _ in range(15):
        seq += [3_000_000] * 40 + [10_000] * 3
    recs = feed(v, seq)
    check("3 short pauses absorbed (no release until end)",
          all(r["state"] != RELEASED for r in recs[:-4]) and recs[35]["active"] == 1)

    # 3b long pause releases
    v = CandVad(cfg)
    seq = [3_000_000] * 60 + [10_000] * 100
    recs = feed(v, seq)
    states = [r["state"] for r in recs]
    check("3b long pause -> release", RELEASED in states[60:])

    # 4 refractory engaged after the first release of the steady-loud stream
    cfg4 = CandCfg(refractory_frames=50)
    v = CandVad(cfg4)
    recs = feed(v, [2_000_000] * 2000)
    reasons = [r["reason"] for r in recs]
    check("4 refractory engaged", reasons.count("refractory") > 0,
          f"reasons count {reasons.count('refractory')}")

    # 5 modulation gate ON blocks constant loud background after floor adaptation, but a modulated
    #   (speech-like) stream still activates.
    cfg5 = CandCfg(mod_gate=1)
    v = CandVad(cfg5)
    recs = feed(v, [500_000] * 3000)  # constant: exc ramps to 0 vs ema -> mod_frac low
    check("5a constant loud: no ACTIVE after floor adaptation",
          sum(1 for r in recs[500:] if r["active"]) < 300,
          f"duty late {sum(1 for r in recs[500:] if r['active']) / 2500:.3f}")
    v = CandVad(cfg5)
    seq = []
    for _ in range(30):
        seq += [4_000_000] * 8 + [120_000] * 8      # deep syllabic modulation
    recs = feed(v, seq)
    check("5b modulated loud activates", sum(1 for r in recs if r["active"]) > len(recs) * 0.5)

    # 6 determinism: same stream -> identical trajectory
    v1, v2 = CandVad(cfg), CandVad(cfg)
    s = [1_000] * 20 + [2_000_000] * 40 + [10_000] * 60 + [900_000] * 30
    t1 = [(r["state"], r["active"], r["reason"], r["floor"]) for r in feed(v1, s)]
    t2 = [(r["state"], r["active"], r["reason"], r["floor"]) for r in feed(v2, s)]
    check("6 deterministic trajectory", t1 == t2)

    # 7 hang state outputs active=1 (pause absorption), and a hang that recovers never counted
    v = CandVad(cfg)
    feed(v, [3_000_000] * 3)                       # -> ACTIVE
    recs = feed(v, [10_000] * 5 + [3_000_000] * 10)
    check("7 hang recover keeps active", all(r["active"] == 1 for r in recs),
          f"reasons {[r['reason'] for r in recs]}")
    check("7b HANG observed", HANG in [r["state"] for r in recs] or any(
        r["reason"] in ("hang-recover",) for r in recs))

    # 8 STATIC SPECIAL CASE == frozen PcmVadModel (exact equivalence; used by the runner guard)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "model"))
    from pcm_vad_model import PcmVadModel
    import random as _random
    static = CandCfg(adaptive_floor=0, hangover_enable=0, onset_t_abs=1_000_000,
                     sus_t_abs=250_000, onset_frames=3, offset_frames=5, mod_gate=0)
    rng = _random.Random(7)
    streams = {
        "random": [rng.randrange(0, 2**31 - 1) for _ in range(600)],
        "steps": [0] * 50 + [999_999] * 3 + [1_000_000] * 20 + [249_999] * 6 + [30_000_000] * 30
                 + [1] * 60,
        "boundary": [1_000_000, 999_999, 1_000_000, 1_000_000, 250_000, 249_999, 250_000,
                     250_000, 249_999, 250_000, 5_000_000] * 4,
    }
    for name, seq in streams.items():
        v = CandVad(static)
        m = PcmVadModel(frame_len=256, onset_thresh=1_000_000, offset_thresh=250_000)
        fast = [v.process(e)["active"] for e in seq]
        slow = [1 if m._decide(int(e)).speech_active else 0 for e in seq]
        check(f"8 static==frozen model ({name})", fast == slow,
              f"first diff at {[i for i in range(len(fast)) if fast[i]!=slow[i]][:3]}")

    # 9 threshold invariants under adaptive mode: clamps respected on wild input
    v = CandVad(cfg)
    bad = 0
    for e in [0, 2**31 - 1, 7, 500_000] * 200:
        r = v.process(e)
        if not (cfg.sus_t_abs <= r["thr_quiet"] <= cfg.sus_t_max):
            bad += 1
        if r["thr_on"] < cfg.onset_t_abs:
            bad += 1
        if not (cfg.sus_t_abs <= r["floor"] <= cfg.sus_t_max):
            bad += 1
    check("9 threshold clamps hold", bad == 0, f"violations {bad}")

    print(f"\ntest_cand10b7_models failing= {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
