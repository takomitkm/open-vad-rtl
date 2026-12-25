#!/usr/bin/env python3
"""Phase 10B.7 §2 — unit tests for research_metrics_10b7 (RM-10b.7-v1).

Hand-computed expectations on tiny masks; the KEY property under test is that a latched detector
(active everywhere) must NOT earn onset credit: pre_active counts + zero in-window/at_onset,
while a genuinely-timed detector scores at_onset/in_window. Merge/short-drop conventions match
the frozen v2 stack.

Run: tools/venv/bin/python analysis/benchmark/test_research_metrics_10b7.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research_metrics_10b7 import ResearchCfg, research_metrics

FAIL = 0
CFG = ResearchCfg()


def mk(n, ranges):
    a = np.zeros(n, dtype=np.uint8)
    for s, e in ranges:
        a[s:e] = 1
    return a


def check(name, got, exp):
    global FAIL
    bad = {}
    for k, v in exp.items():
        gv = got.get(k)
        if isinstance(v, list):
            if list(gv or []) != v:
                bad[k] = (gv, v)
        elif isinstance(v, float):
            if gv is None or abs(float(gv) - v) > 1e-6:
                bad[k] = (gv, v)
        elif gv != v:
            bad[k] = (gv, v)
    if bad:
        FAIL += 1
        print(f"FAIL {name}: {bad}")
    else:
        print(f"OK   {name}")


def main() -> int:
    # 1 perfect alignment: pred run == gt run exactly
    r = research_metrics(mk(60, [(10, 30)]), mk(60, [(10, 30)]), CFG)
    check("1 exact", r, {"gt_events": 1, "at_onset": 1, "in_window": 0, "pre_active": 0,
                         "late_or_miss": 0, "frame_coverage": 1.0, "fragmented_events": 0,
                         "bg_false_runs": 0, "stuck_on": False, "overhang_frames": [0]})

    # 2 latch (active everywhere): NO onset credit, all pre_active, stuck_on true
    n = 120
    r = research_metrics(mk(n, [(0, n)]), mk(n, [(40, 70)]), CFG)
    check("2 latch => no onset credit", r, {"gt_events": 1, "pre_active": 1, "at_onset": 0,
                                            "in_window": 0, "late_or_miss": 0,
                                            "onset_lat_frames": [], "lead_frames": [40],
                                            "frame_coverage": 1.0, "stuck_on": True,
                                            "bg_longest_false_run": 50, "multi_event_run_events": 0})

    # 3 in-window onset: pred starts 4 frames after gt onset
    r = research_metrics(mk(60, [(14, 30)]), mk(60, [(10, 30)]), CFG)
    check("3 in-window", r, {"in_window": 1, "onset_lat_frames": [4], "pre_active": 0,
                             "frame_coverage": round(16 / 20, 4)})

    # 4 late beyond window (window=20): start 25 after onset; coverage still >0 late
    r = research_metrics(mk(80, [(35, 40)]), mk(80, [(10, 40)]), CFG)
    check("4 late beyond window", r, {"late_or_miss": 1, "in_window": 0, "uncovered_events": 0,
                                      "event_coverage": [0.1667]})

    # 5 fully missed: pred nowhere near
    r = research_metrics(mk(80, [(60, 66)]), mk(80, [(10, 30)]), CFG)
    check("5 missed", r, {"late_or_miss": 1, "uncovered_events": 1, "event_coverage": [0.0],
                          "bg_false_runs": 1, "frame_coverage": 0.0})

    # 6 fragmentation: two pred runs around a >5-frame dropout inside one gt event
    r = research_metrics(mk(80, [(10, 20), (30, 40)]), mk(80, [(10, 40)]), CFG)
    check("6 fragmented", r, {"fragmented_events": 1, "intra_speech_false_releases": 1,
                              "at_onset": 1, "frame_coverage": round(20 / 30, 4)})

    # 6b dropout <= merge gap stays single run (no fragmentation)
    r = research_metrics(mk(80, [(10, 20), (24, 40)]), mk(80, [(10, 40)]), CFG)
    check("6b merged gap", r, {"fragmented_events": 0, "intra_speech_false_releases": 0,
                               "frame_coverage": round(26 / 30, 4)})

    # 7 multi-event span: one run covering two gt events (the 10B.5 music0 shape)
    r = research_metrics(mk(90, [(8, 60)]), mk(90, [(10, 30), (40, 60)]), CFG)
    check("7 span two events", r, {"pre_active": 2, "multi_event_run_events": 2,
                                   "uncovered_events": 0, "frame_coverage": 1.0,
                                   "runs_per_gt_event": 0.5})

    # 8 short gt event uncounted; short pred run dropped
    r = research_metrics(mk(60, [(10, 12), (30, 40)]), mk(60, [(45, 47)]), CFG)
    check("8 filters", r, {"gt_events": 0, "pred_runs": 1, "bg_false_runs": 1})

    # 9 gap release + FAST reentry between events. Gap behaviour is measured on the RAW pred
    # frame state (hangover semantics); merge only affects run-level counting.
    # pred runs (20,30),(34,50); gt gap [30,40): raw inactive 30..33 then active 34 -> released
    # and reentered 4 <= 16 window. Merged (gap 4 <= 5) => single span over both events.
    r = research_metrics(mk(80, [(20, 30), (34, 50)]), mk(80, [(20, 30), (40, 50)]), CFG)
    check("9 gap release + fast reentry", r, {"gaps_ge_min": 1, "gaps_released": 1,
                                              "gaps_reentered": 1, "fragmented_events": 0,
                                              "multi_event_run_events": 2})

    # 9b real release in gap then reentry > window (slow reentry)
    r = research_metrics(mk(120, [(20, 30), (60, 70)]), mk(120, [(20, 30), (40, 70)]), CFG)
    # gt gap [30,40) len 10; pred inactive 30..60 -> released in gap; reentry from release (30)
    # to next start (60) = 30 > 16 -> not reentered-fast
    check("9b released, slow reentry", r, {"gaps_ge_min": 1, "gaps_released": 1,
                                           "gaps_reentered": 0})

    # 10 overhang: pred stays 8 frames past event end then releases
    r = research_metrics(mk(80, [(10, 38)]), mk(80, [(10, 30)]), CFG)
    check("10 overhang", r, {"overhang_frames": [8], "overhang_capped": 0, "at_onset": 1,
                             "bg_false_frames": 8})

    # 11 empty everything
    r = research_metrics(mk(40, []), mk(40, []), CFG)
    check("11 empty", r, {"gt_events": 0, "pred_runs": 0, "frame_coverage": 0.0,
                          "stuck_on": False, "bg_false_runs": 0})

    # 12 noise-only shape: all-zero gt, one long pred run -> stuck, no events
    r = research_metrics(mk(100, [(0, 100)]), mk(100, []), CFG)
    check("12 noise-only stuck", r, {"gt_events": 0, "bg_false_runs": 1, "stuck_on": True,
                                     "bg_longest_false_run": 100, "false_active_ratio": 1.0})

    print(f"\ntest_research_metrics_10b7 failing= {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
