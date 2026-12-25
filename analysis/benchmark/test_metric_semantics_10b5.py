#!/usr/bin/env python3
"""Phase 10B.5 §2 — semantic validation of event_metrics_v2 via hand-built synthetic cases.

Each case is a tiny pred/gt frame mask with EXACTLY known runs; the asserted values are derived
by hand from the documented rules, not from running the code. This PROVES the metric semantics
(matching, merge, short filters, one-to-one, one-to-many, negative/positive onset latency,
lead-noise activation, stuck-on, boundary, empty) rather than relying on code reading.

Run: tools/venv/bin/python analysis/benchmark/test_metric_semantics_10b5.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from event_metrics_v2 import EventMatchConfig, event_metrics_v2

FAIL = 0
CFG = EventMatchConfig()   # merge_gap=5, min_event=3, min_pred=3, overlap=0.5, stuck 30/0.5
FM = 16.0                  # ms per frame at 256/16000


def mask(n, ranges):
    a = np.zeros(n, dtype=np.uint8)
    for s, e in ranges:
        a[s:e] = 1
    return a


def check(name, got, exp):
    global FAIL
    ok = all((got[k] is None and v is None) or (v is not None and got[k] is not None and abs(float(got[k]) - float(v)) < 1e-6)
             for k, v in exp.items())
    if not ok:
        FAIL += 1
        bad = {k: (got.get(k), v) for k, v in exp.items()
               if not ((got.get(k) is None and v is None) or (v is not None and got.get(k) is not None and abs(float(got[k]) - float(v)) < 1e-6))}
        print(f"FAIL {name}: {bad}")
    else:
        print(f"OK   {name}")


def m(pred, gt, n):
    return event_metrics_v2(np.asarray(pred), np.asarray(gt), cfg=CFG)


def main() -> int:
    # 1 perfect match
    r = m(mask(50, [(10, 20)]), mask(50, [(10, 20)]), 50)
    check("1 perfect", r, {"tp_events": 1, "fp_events": 0, "fn_events": 0, "onset_lat_ms_mean": 0.0,
                           "offset_lat_ms_mean": 0.0, "event_precision": 1.0, "event_recall": 1.0,
                           "detector_stuck_on": False, "one_to_many": 0})

    # 2 early activation (pred before gt, overlaps fully)
    r = m(mask(50, [(5, 20)]), mask(50, [(10, 20)]), 50)
    check("2 early activation", r, {"tp_events": 1, "fp_events": 0, "fn_events": 0,
                                    "onset_lat_ms_mean": -5 * FM, "offset_lat_ms_mean": 0.0})

    # 3 delayed activation (pred inside gt, tail)
    r = m(mask(50, [(15, 20)]), mask(50, [(10, 20)]), 50)
    check("3 delayed onset", r, {"tp_events": 1, "fn_events": 0, "onset_lat_ms_mean": 5 * FM})

    # 4 lead-noise activation ending BEFORE gt onset -> not a match (fp + fn)
    r = m(mask(60, [(5, 12)]), mask(60, [(20, 30)]), 60)
    check("4 lead-only activation", r, {"tp_events": 0, "fp_events": 1, "fn_events": 1,
                                        "onset_lat_ms_mean": None})

    # 5 active before onset, off just after onset (1-frame overlap < need) -> no match
    r = m(mask(60, [(15, 21)]), mask(60, [(20, 30)]), 60)
    check("5 sliver overlap no match", r, {"tp_events": 0, "fp_events": 1, "fn_events": 1})

    # 6 lead-noise activation SPANNING whole speech event -> TP but noise frames counted as
    #   false occupancy / longest false, NOT as an extra fp event
    r = m(mask(80, [(5, 30)]), mask(80, [(20, 30)]), 80)
    check("6 span speech (cross onset)", r, {"tp_events": 1, "fp_events": 0, "fn_events": 0,
                                             "onset_lat_ms_mean": -15 * FM,
                                             "longest_false_activation_s": 15 * FM / 1000.0})

    # 7 pred after onset, misses first half but overlaps >= half -> TP, big positive onset
    r = m(mask(80, [(31, 40)]), mask(80, [(20, 40)]), 80)
    check("7 missed first half", r, {"tp_events": 1, "onset_lat_ms_mean": 11 * FM})

    # 8 one pred covers two gt events -> first matched, second fn, one_to_many flagged
    r = m(mask(80, [(8, 27)]), mask(80, [(10, 15), (20, 25)]), 80)
    check("8 pred covers two gt", r, {"tp_events": 1, "fp_events": 0, "fn_events": 1, "one_to_many": 1})

    # 9 two pred events (gap > merge_gap) around one gt -> better one matched, other fp
    r = m(mask(80, [(8, 20), (27, 45)]), mask(80, [(10, 40)]), 80)
    check("9 two pred cover one gt", r, {"tp_events": 1, "fp_events": 1, "fn_events": 0})

    # 9b two pred within merge_gap of each other -> merged -> single TP, no spurious fp
    r = m(mask(80, [(8, 20), (24, 45)]), mask(80, [(10, 40)]), 80)
    check("9b pred merge within gap", r, {"tp_events": 1, "fp_events": 0, "fn_events": 0,
                                          "pred_events": 1})

    # 10 long stuck-on, no speech
    r = m(mask(100, [(0, 100)]), mask(100, []), 100)
    check("10 stuck-on no gt", r, {"tp_events": 0, "fp_events": 1, "fn_events": 0,
                                   "false_active_ratio": 1.0, "detector_stuck_on": True,
                                   "longest_false_activation_s": 100 * FM / 1000.0})

    # 10b stuck-on threshold: longest FP run < 50% of non-speech -> not stuck
    r = m(mask(100, [(0, 40)]), mask(100, []), 100)
    check("10b under stuck threshold", r, {"detector_stuck_on": False})

    # 11 noise-only recording (short blip < min_pred dropped)
    r = m(mask(60, [(10, 12)]), mask(60, []), 60)
    check("11 noise-only short blip dropped", r, {"pred_events": 0, "fp_events": 0,
                                                 "dropped_short_pred_events": 1,
                                                 "false_active_ratio": round(2 / 60, 4)})

    # 12 gt event shorter than min_event_frames -> uncountable, not a fn
    r = m(mask(60, []), mask(60, [(20, 22)]), 60)
    check("12 gt too short dropped", r, {"gt_events": 0, "fn_events": 0, "gt_too_short_dropped": 1})

    # 13 empty pred and empty gt -> zeros, no div-by-zero
    r = m(mask(40, []), mask(40, []), 40)
    check("13 both empty", r, {"tp_events": 0, "fp_events": 0, "fn_events": 0,
                               "event_precision": 0.0, "event_recall": 0.0, "event_f1": 0.0,
                               "detector_stuck_on": False})

    # 14 pred continues AFTER gt end (offset positive) but overlaps >= half -> TP
    r = m(mask(80, [(10, 45)]), mask(80, [(10, 30)]), 80)
    check("14 tail past gt end", r, {"tp_events": 1, "offset_lat_ms_mean": 15 * FM,
                                     "longest_false_activation_s": 15 * FM / 1000.0})

    # 15 fragmentation during speech (dropout > merge_gap) -> two pred, one gt, extra fp
    r = m(mask(80, [(10, 20), (30, 40)]), mask(80, [(10, 40)]), 80)
    check("15 mid-speech dropout fragmentation", r, {"tp_events": 1, "fp_events": 1,
                                                     "fn_events": 0})

    # 16 boundary-touch: gt flush to start, pred flush to end
    r = m(mask(40, [(0, 40)]), mask(40, [(0, 30)]), 40)
    check("16 boundary flags", r, {"tp_events": 1, "gt_boundary_touch": 1, "pred_boundary_touch": 1})

    print(f"\ntest_metric_semantics_10b5 failing= {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
