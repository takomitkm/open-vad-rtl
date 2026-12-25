"""Regression tests for Phase 10B.1 event-level metrics (run: python3 test_event_metrics.py)."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from event_metrics import event_metrics, segments

fails = 0
def check(name, cond):
    global fails
    print(("OK  " if cond else "FAIL"), name)
    fails += 0 if cond else 1

# segments()
check("segments basic", segments(np.array([0,1,1,0,1])) == [(1,3),(4,5)])
check("segments empty", segments(np.zeros(4,dtype=bool)) == [])

# Frame all-False pred vs all-True gt: no predicted events -> 0 fp_event, 1 fn_event
m = event_metrics(np.zeros(10,dtype=np.uint8), np.ones(10,dtype=np.uint8))
check("all miss: fn_event=1 fp_event=0", m["fn_event"]==1 and m["fp_event"]==0 and m["pred_events"]==0)

# one sustained false activation over noise = 1 EVENT (not N frames)
pred = np.ones(200, dtype=np.uint8); gt = np.zeros(200, dtype=np.uint8)
m = event_metrics(pred, gt)
check("1 sustained FA = 1 event", m["fp_event"]==1 and m["pred_events"]==1 and m["active_frames"]==200)
# 200 frames * 16 ms = 3.2 s; event FA/hour = 1*3600/3.2 = 1125
check("event FA/hour math", abs(m["false_speech_events_per_hour"] - 1125.0) < 0.01)
# frame FA/hour (the OLD conflated metric) would be 200*3600/3.2 = 225000 -> differs by 200x
frame_fa = m["active_frames"]*3600/(200*256/16000)
check("frame vs event FA/h differ", frame_fa > m["false_speech_events_per_hour"]*100)

# perfect detection: single event matched
pred = np.array([0,0,1,1,1,1,0,0],dtype=np.uint8); gt=np.array([0,1,1,1,1,1,0,0],dtype=np.uint8)
m = event_metrics(pred, gt)
check("perfect single event", m["tp_event"]==1 and m["fp_event"]==0 and m["fn_event"]==0 and m["event_precision"]==1.0)

# two predicted events, one overlaps gt, one does not -> tp=1 fp=1
pred = np.array([1,1,0,0,0,0,0,0],dtype=np.uint8)  # false start at 0
pred2 = pred.copy(); pred2[6]=1; pred2[7]=1
gt = np.array([0,0,0,1,1,0,0,0],dtype=np.uint8)    # speech only at 3..4
# recompute: pred segments (0,2),(6,8); gt (3,5) -> neither overlaps -> fp=2
m = event_metrics(pred2, gt)
check("two disjoint false starts", m["fp_event"]==2 and m["tp_event"]==0)
print("test_event_metrics failing=", fails)
sys.exit(1 if fails else 0)
