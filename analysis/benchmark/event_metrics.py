"""Phase 10B.1: event-level VAD metrics (independent of frame-level classification).

These are ADDITIVE to the historical frame-level metrics; they do not change any
frame-level number, threshold, or detector. Motivation (audit finding): the existing
`false_alarms_per_hour` in run_benchmark.metrics() counts FP *frames* / wall-hour, so a
single continuous 30s false activation is charged as ~1875 alarms. For an endpoint/
product the meaningful rate is false *speech-start events* per hour. Both are reported
side by side and clearly named.

Definitions (frame grid = FRAME/SR = 16 ms):
  - A predicted segment = maximal run of pred==1. A ground-truth segment = maximal run
    of gt==1.
  - Event match: predicted segment overlaps a ground-truth segment by >=1 frame.
  - TP_event: predicted segments that match some GT segment (each predicted segment
    counted once). FP_event: predicted segments matching no GT segment (false starts).
    FN_event: GT segments with no matching predicted segment (missed speech events).
  - false_speech_events_per_hour = FP_event * 3600 / seconds.
  - event_precision = TP_event/(TP_event+FP_event); event_recall = TP_event/(TP_event+FN_event).
"""
from __future__ import annotations
import numpy as np

FRAME = 256
SR = 16000


def segments(mask: np.ndarray):
    out = []
    n = len(mask)
    i = 0
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def event_metrics(pred: np.ndarray, gt: np.ndarray, frame: int = FRAME, sr: int = SR) -> dict:
    n = min(len(pred), len(gt))
    p, g = pred[:n].astype(bool), gt[:n].astype(bool)
    ps, gs = segments(p), segments(g)
    tp_event = 0
    fp_event = 0
    for a, b in ps:
        if any(min(b, y) - max(a, x) > 0 for x, y in gs):
            tp_event += 1
        else:
            fp_event += 1
    fn_event = sum(1 for x, y in gs if not any(min(b, y) - max(a, x) > 0 for a, b in ps))
    seconds = n * frame / sr
    eprec = tp_event / (tp_event + fp_event) if tp_event + fp_event else 0.0
    erec = tp_event / (tp_event + fn_event) if tp_event + fn_event else 0.0
    return {
        "pred_events": len(ps), "gt_events": len(gs),
        "tp_event": tp_event, "fp_event": fp_event, "fn_event": fn_event,
        "event_precision": round(eprec, 4), "event_recall": round(erec, 4),
        "false_speech_events_per_hour": round(fp_event * 3600 / seconds, 2) if seconds else 0.0,
        "missed_speech_events": fn_event,
        "active_frames": int(np.sum(p)),
        "fp_frames": int(np.sum(p & ~g)),
        "false_positive_frame_fraction": round(float(np.sum(p & ~g)) / max(1, int(np.sum(~g))), 4),
    }
