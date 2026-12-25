"""Phase 10B.2 regression tests for event_metrics_v2 (EVAL-1/EVAL-3).

Run:  ~/workspace/open-vad-rtl/tools/venv/bin/python \
      analysis/benchmark/test_event_metrics_v2.py    # exit 0 = all pass

Covers all ten boundary behaviors required by the task:
  all-inactive, all-active (stuck-on), single short false blip, continuous false activation,
  event merge by gap, event split by larger gap, matched event with confirmation lag,
  missed event, partial overlap at/under threshold, boundary-clipped events,
  plus empty input and sub-frame input.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from event_metrics_v2 import EventMatchConfig, event_metrics_v2, frame_metrics  # noqa: E402

fails = 0


def check(name, cond):
    global fails
    print(("OK  " if cond else "FAIL"), name)
    if not cond:
        fails += 1


def mk(n, runs):
    m = np.zeros(n, dtype=np.uint8)
    for a, b in runs:
        m[a:b] = 1
    return m


# 1. all-inactive prediction, all-speech GT: 0 pred events, all GT missed
gt = mk(60, [(0, 60)])
pr = np.zeros(60, dtype=np.uint8)
m = event_metrics_v2(pr, gt)
check("1 all-inactive: fn=1(fp=0), recall 0", m["fn_events"] == 1 and m["fp_events"] == 0 and m["event_recall"] == 0.0)

# 2. all-active prediction on all-non-speech GT (stuck-on)
gt0 = np.zeros(120, dtype=np.uint8)
pr1 = np.ones(120, dtype=np.uint8)
m = event_metrics_v2(pr1, gt0)
check("2 stuck-on: 1 merged fp event", m["fp_events"] == 1 and m["pred_events"] == 1)
check("2 stuck-on flagged", bool(m["detector_stuck_on"]))
check("2 stuck-on occupancy ~1", m["false_active_ratio"] == 1.0)
check("2 stuck-on mass = frames", m["fp_event_frame_mass"] == 120)
check("2 longest false = full span", abs(m["longest_false_activation_s"] - 120 * 256 / 16000) < 1e-6)

# 3. single short false blip (< min_pred_event_frames) is dropped from events
gt0 = np.zeros(50, dtype=np.uint8)
pr = mk(50, [(10, 12)])  # 2 frames
m = event_metrics_v2(pr, gt0)
check("3 short blip dropped", m["pred_events"] == 0 and m["dropped_short_pred_events"] == 1 and m["fp_events"] == 0)
f = frame_metrics(pr, gt0)
check("3 frame metrics still count blip", f["fp_frames"] == 2)

# 4. continuous false activation: 1 event + duration reported (same as 2 but partial span)
gt_half = mk(100, [(0, 40)])          # speech 0..39, non-speech 40..99
pr_cont = mk(100, [(40, 100)])        # false activation over whole tail
m = event_metrics_v2(pr_cont, gt_half)
check("4 continuous FP: 1 event", m["fp_events"] == 1)
check("4 duration 60f = 960ms", abs(m["false_act_dur_ms_max"] - 960.0) < 0.01)
check("4 stuck-on (60f >= 0.5*60)", bool(m["detector_stuck_on"]))

# 5. two predicted runs separated by gap <= merge_gap_frames merge into one event
gt_s = mk(100, [(5, 15), (60, 70)])
pr_m = mk(100, [(5, 15), (60, 70)])
# first: introduce a gap of exactly 5 between two runs of the SAME predicted event
pr_mg = mk(100, [(30, 40), (45, 55)])   # gap 45-40=5 -> merge
gt_mg = np.zeros(100, dtype=np.uint8)
m = event_metrics_v2(pr_mg, gt_mg)
check("5 gap<=merge_gap -> 1 event", m["pred_events"] == 1 and m["fp_events"] == 1)
check("5 no GT -> fn=0, gt_too_short=0", m["fn_events"] == 0 and m["gt_too_short_dropped"] == 0)

# 6. gap larger than merge_gap stays two events
pr_mg2 = mk(100, [(30, 40), (46, 56)])  # gap 6 > 5
m = event_metrics_v2(pr_mg2, np.zeros(100, dtype=np.uint8))
check("6 gap>merge_gap -> 2 events", m["pred_events"] == 2 and m["fp_events"] == 2)

# 7. correct match with realistic confirmation lag (pred starts 3 frames late)
gt7 = mk(100, [(20, 40)])               # 20-frame GT speech
pr7 = mk(100, [(22, 41)])               # onset +2, offset +1 (confirmation delay pattern)
m = event_metrics_v2(pr7, gt7)
check("7 matched TP", m["tp_events"] == 1 and m["fp_events"] == 0 and m["fn_events"] == 0)
check("7 onset latency +32ms", abs(m["onset_lat_ms_mean"] - 2 * 16.0) < 0.01)
check("7 offset latency +16ms", abs(m["offset_lat_ms_mean"] - 1 * 16.0) < 0.01)

# 8. missed speech event: pred far away -> GT missed, pred FP
gt8 = mk(100, [(10, 30)])
pr8 = mk(100, [(60, 75)])
m = event_metrics_v2(pr8, gt8)
check("8 missed + false = 1 each", m["fn_events"] == 1 and m["fp_events"] == 1 and m["tp_events"] == 0)

# 9. partial overlap exactly at / under threshold
#    GT(0,10) len10, pred(1,6) overlap 5 = 0.5*min(10,5)=2.5->ceil 3  => match
#    GT(0,10) len10, pred(8,11) overlap 2 vs min(10,3)=3 -> need ceil(1.5)=2 => 2>=2 match
#    pick a below-threshold case: GT(0,10), pred(5,10+4=14): overlap 5, min(10,9)=9, need 5 -> match
#    construct under: GT(0,20), pred(12,20+): overlap 8 vs need 10 -> NO match
gt9 = mk(40, [(0, 20)])
pr9 = mk(40, [(12, 26)])
m = event_metrics_v2(pr9, gt9)
# overlap = min(20,26)-max(0,12)=8; min len = 14 -> need ceil(7)=7 -> 8>=7 matches!
check("9a overlap>=need matches", m["tp_events"] == 1)
pr9b = mk(40, [(14, 26)])  # overlap 6 vs need ceil(0.5*12)=6 -> matches (boundary EQUAL)
m = event_metrics_v2(pr9b, gt9)
check("9b equality boundary matches", m["tp_events"] == 1)
pr9c = mk(40, [(15, 26)])  # overlap 5 vs need ceil(0.5*11)=6 -> no match
m = event_metrics_v2(pr9c, gt9)
check("9c below threshold no match", m["tp_events"] == 0 and m["fp_events"] == 1 and m["fn_events"] == 1)

# 10. boundary-clipped events counted + flagged
gt10 = mk(50, [(0, 10)])     # starts at array start (truncated at left)
pr10 = mk(50, [(0, 12)])
m = event_metrics_v2(pr10, gt10)
check("10 boundary events counted", m["tp_events"] == 1)
check("10 gt boundary flagged", m["gt_boundary_touch"] == 1 and m["pred_boundary_touch"] == 1)

# 11. empty input
m = event_metrics_v2(np.zeros(0, dtype=np.uint8), np.zeros(0, dtype=np.uint8))
check("11 empty zeros, no crash", m["frames_eval"] == 0 and m["seconds_eval"] == 0.0)

# 12. sub-frame-ish input (1 frame)
m = event_metrics_v2(np.ones(1, dtype=np.uint8), np.zeros(1, dtype=np.uint8))
check("12 n=1 pred event dropped (<3f)", m["dropped_short_pred_events"] == 1)
f = frame_metrics(np.ones(1, dtype=np.uint8), np.zeros(1, dtype=np.uint8))
check("12 frame metric n=1 fp=1", f["fp_frames"] == 1)

# 13. GT too short excluded from countable targets (task rule 1)
gt13 = mk(60, [(20, 22)])    # 2-frame GT speech
pr13 = mk(60, [(20, 23)])
m = event_metrics_v2(pr13, gt13)
check("13 short GT excluded", m["gt_events"] == 0 and m["gt_too_short_dropped"] == 1 and m["fn_events"] == 0)

# 14. legacy alias equals canonical frame FA/hour value
f = frame_metrics(mk(100, [(0, 50)]), np.zeros(100, dtype=np.uint8))
check("14 alias==canonical", f["false_alarms_per_hour"] == f["false_positive_frames_per_hour"])
check("14 frame FA/h value", abs(f["false_positive_frames_per_hour"] - 50 * 3600 / (100 * 256 / 16000)) < 0.1)

# 15. config actually changes behavior (merge_gap=0 disables merging)
m0 = event_metrics_v2(pr_mg, gt_mg, cfg=EventMatchConfig(merge_gap_frames=0))
check("15 merge_gap=0 -> no merge", m0["pred_events"] == 2)

# 16. one_to_many flag: one merged pred covering two GT events (gap 5 merges pred side)
gt16 = mk(100, [(20, 30), (45, 55)])    # GT gap 15 -> separate GT events (both >=3f)
pr16 = mk(100, [(20, 30), (35, 55)])    # pred gap 5 -> merges to (20,55)
m = event_metrics_v2(pr16, gt16)
check("16 one_to_many flagged", m["one_to_many"] >= 1)

print("test_event_metrics_v2 failing=", fails)
sys.exit(1 if fails else 0)
