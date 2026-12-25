"""Phase 10B.2 configurable event-level VAD metrics (EVAL-1/EVAL-3 fix).

Semantics preserved from 10B.1 `event_metrics.py` for the simple cases; this module adds a
full, configurable event-matching pipeline. All rules are documented in
docs/phase-10b.2-evaluation-methodology.md; defaults below:

Matching rules (frame grid; frame duration = frame/sr, default 256/16000 = 16 ms):
  1. GT segments shorter than `min_event_frames` (3 = 48 ms) are not countable targets
     (a 3-frame onset confirmation makes them undetectable in principle). Excluded and
     reported in `gt_too_short_dropped`.
  2. Predicted runs separated by <= `merge_gap_frames` (5 = 80 ms, the offset confirmation)
     of inactivity are merged before counting (hangover-tolerant events).
  3. Predicted segments shorter than `min_pred_event_frames` (3) after merging are dropped
     from event counting (`dropped_short_pred_events`); frame-level metrics are computed
     separately and are not affected.
  4. GT<->pred match: overlap >= max(1, ceil(overlap_ratio * min(gt_len, pred_len))) frames.
  5. One-to-one greedy matching in GT time order (best overlap first). A predicted segment
     overlapping additional unclaimed GT segments raises `one_to_many`.
  6. Unmatched predicted events -> `fp_events` (false activations). Unmatched GT -> `fn_events`
     (missed speech events).
  7. Rates: false/true events per hour use evaluated wall seconds (frames*frame/sr).

Latency / duration (matched pairs only):
  onset = (pred_start - gt_start)*frame_ms, offset = (pred_end - gt_end)*frame_ms (positive
  = lags). timely_onset/offset_ratio count |latency| <= tol (320 ms / 500 ms default).

Stuck-on handling (EVAL-3):
  - fp_event_frame_mass: frames inside unmatched predicted events.
  - false_active_ratio: FP frames / all non-speech frames (occupancy).
  - longest_false_activation_s: longest continuous active run on non-speech.
  - detector_stuck_on: non-speech mass >= 30 frames AND longest FP run >= 50% of the
    non-speech frames in the recording. A never-turns-off detector is therefore flagged
    stuck-on even when it yields only one merged false event.

Boundary rule: segments touching the array start/end are counted and flagged via
gt/pred_boundary_touch. Empty/short inputs (no frames, all-zero masks) return zero metrics.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

FRAME = 256
SR = 16000


@dataclass
class EventMatchConfig:
    min_event_frames: int = 3          # GT events shorter than this are uncountable
    merge_gap_frames: int = 5          # merge predicted runs separated by <= this idle gap
    min_pred_event_frames: int = 3     # drop merged predicted events shorter than this
    overlap_ratio: float = 0.5         # match needs overlap >= ratio*min(len_gt,len_pred)
    onset_tol_ms: float = 320.0
    offset_tol_ms: float = 500.0
    stuck_on_min_nonspeech: int = 30   # recording needs >=30 non-speech frames to judge
    stuck_on_frac: float = 0.5         # longest FP run >= frac of non-speech mass


def _runs(mask: np.ndarray):
    out = []
    n = len(mask)
    i = 0
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            out.append([i, j])
            i = j
        else:
            i += 1
    return out


def merge_runs(runs, gap: int):
    """Merge runs whose separating idle gap <= gap frames."""
    if not runs:
        return []
    merged = [list(runs[0])]
    for a, b in runs[1:]:
        if a - merged[-1][1] <= gap:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return merged


def _percentile(vals, p):
    if not vals:
        return None
    return round(float(np.percentile(np.asarray(vals, dtype=float), p)), 1)


def event_metrics_v2(pred: np.ndarray, gt: np.ndarray, frame: int = FRAME, sr: int = SR,
                     cfg: EventMatchConfig = None) -> dict:
    cfg = cfg or EventMatchConfig()
    n = min(len(pred), len(gt))
    out = {
        "frames_eval": n, "seconds_eval": round(n * frame / sr, 3),
        "gt_events": 0, "pred_events": 0, "gt_too_short_dropped": 0,
        "dropped_short_pred_events": 0, "tp_events": 0, "fp_events": 0, "fn_events": 0,
        "one_to_many": 0, "event_precision": 0.0, "event_recall": 0.0, "event_f1": 0.0,
        "true_events_per_hour": 0.0, "false_events_per_hour": 0.0,
        "onset_lat_ms_mean": None, "onset_lat_ms_median": None, "onset_lat_ms_p95": None,
        "offset_lat_ms_mean": None, "offset_lat_ms_median": None, "offset_lat_ms_p95": None,
        "timely_onset_ratio": None, "timely_offset_ratio": None,
        "act_dur_ms_mean": None, "act_dur_ms_median": None, "act_dur_ms_p95": None,
        "act_dur_ms_max": None, "false_act_dur_ms_max": None,
        "fp_event_frame_mass": 0, "false_active_ratio": 0.0,
        "longest_false_activation_s": 0.0, "detector_stuck_on": False,
        "gt_boundary_touch": 0, "pred_boundary_touch": 0,
    }
    if n == 0:
        return out
    fm = frame / sr * 1000.0
    p = pred[:n].astype(bool)
    g = gt[:n].astype(bool)

    gt_runs = _runs(g)
    gt_segs = []
    for a, b in gt_runs:
        if (b - a) < cfg.min_event_frames:
            out["gt_too_short_dropped"] += 1
        else:
            if a == 0 or b == n:
                out["gt_boundary_touch"] += 1
            gt_segs.append((a, b))

    kept = []
    for a, b in merge_runs(_runs(p), cfg.merge_gap_frames):
        if (b - a) < cfg.min_pred_event_frames:
            out["dropped_short_pred_events"] += 1
        else:
            if a == 0 or b == n:
                out["pred_boundary_touch"] += 1
            kept.append((a, b))

    out["gt_events"] = len(gt_segs)
    out["pred_events"] = len(kept)

    used = set()
    lat_on, lat_off = [], []
    timely_on = timely_off = 0
    for ga, gb in gt_segs:
        best, best_ov = None, 0
        for idx, (pa, pb) in enumerate(kept):
            if idx in used:
                continue
            ov = min(gb, pb) - max(ga, pa)
            if ov <= 0:
                continue
            need = max(1, math.ceil(cfg.overlap_ratio * min(gb - ga, pb - pa)))
            if ov >= need and ov > best_ov:
                best, best_ov = idx, ov
        if best is None:
            out["fn_events"] += 1
            continue
        used.add(best)
        out["tp_events"] += 1
        pa, pb = kept[best]
        # one_to_many: matched pred segment also overlaps OTHER GT runs (e.g. an event pair
        # merged by merge_gap consuming two GT events). Flags the ambiguity; the other GT
        # still gets its own match attempt (and fn_events if unmatched).
        for qa, qb in gt_runs:
            if (qa, qb) == (ga, gb):
                continue
            if min(qb, pb) - max(qa, pa) > 0:
                out["one_to_many"] += 1
                break
        ol = (pa - ga) * fm
        fl = (pb - gb) * fm
        lat_on.append(ol)
        lat_off.append(fl)
        timely_on += abs(ol) <= cfg.onset_tol_ms
        timely_off += abs(fl) <= cfg.offset_tol_ms

    out["fp_events"] = len(kept) - len(used)
    tp, fp, fn = out["tp_events"], out["fp_events"], out["fn_events"]
    out["event_precision"] = round(tp / (tp + fp), 4) if tp + fp else 0.0
    out["event_recall"] = round(tp / (tp + fn), 4) if tp + fn else 0.0
    if out["event_precision"] + out["event_recall"] > 0:
        out["event_f1"] = round(
            2 * out["event_precision"] * out["event_recall"]
            / (out["event_precision"] + out["event_recall"]), 4)
    seconds = n * frame / sr
    out["true_events_per_hour"] = round(tp * 3600 / seconds, 2) if seconds else 0.0
    out["false_events_per_hour"] = round(fp * 3600 / seconds, 2) if seconds else 0.0

    if lat_on:
        out["onset_lat_ms_mean"] = round(float(np.mean(lat_on)), 1)
        out["onset_lat_ms_median"] = _percentile(lat_on, 50)
        out["onset_lat_ms_p95"] = _percentile(lat_on, 95)
        out["offset_lat_ms_mean"] = round(float(np.mean(lat_off)), 1)
        out["offset_lat_ms_median"] = _percentile(lat_off, 50)
        out["offset_lat_ms_p95"] = _percentile(lat_off, 95)
        out["timely_onset_ratio"] = round(timely_on / len(lat_on), 4)
        out["timely_offset_ratio"] = round(timely_off / len(lat_off), 4)

    if kept:
        durs = [(b - a) * fm for a, b in kept]
        out["act_dur_ms_mean"] = round(float(np.mean(durs)), 1)
        out["act_dur_ms_median"] = _percentile(durs, 50)
        out["act_dur_ms_p95"] = _percentile(durs, 95)
        out["act_dur_ms_max"] = round(float(np.max(durs)), 1)

    matched_mask = np.zeros(n, dtype=bool)
    for idx in used:
        a, b = kept[idx]
        matched_mask[a:b] = True
    out["fp_event_frame_mass"] = int(np.sum(p & ~matched_mask))
    nonsp = int(np.sum(~g))
    out["false_active_ratio"] = round(float(np.sum(p & ~g)) / nonsp, 4) if nonsp else 0.0
    longest = max((b - a for a, b in _runs(p & ~g)), default=0)
    out["false_act_dur_ms_max"] = round(longest * fm, 1)
    out["longest_false_activation_s"] = round(longest * frame / sr, 3)
    if nonsp >= cfg.stuck_on_min_nonspeech:
        out["detector_stuck_on"] = bool(longest >= cfg.stuck_on_frac * nonsp)
    return out


def frame_metrics(pred: np.ndarray, gt: np.ndarray, frame: int = FRAME, sr: int = SR) -> dict:
    """Frame-level metrics; numbers identical to the 10B.1 pipeline. Canonical FA/hour name is
    `false_positive_frames_per_hour`; the legacy alias `false_alarms_per_hour` keeps its old
    (frame-occupancy) numeric meaning for reproducibility and is documented as deprecated."""
    n = min(len(pred), len(gt))
    p, g = pred[:n].astype(bool), gt[:n].astype(bool)
    tp = int(np.sum(p & g)); fp = int(np.sum(p & ~g))
    fn = int(np.sum(~p & g)); tn = int(np.sum(~p & ~g))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    seconds = n * frame / sr
    fa = round(fp * 3600 / seconds, 1) if seconds else 0.0
    return {
        "tp_frames": tp, "fp_frames": fp, "fn_frames": fn, "tn_frames": tn,
        "frame_precision": round(prec, 4), "frame_recall": round(rec, 4),
        "frame_f1": round(2 * prec * rec / (prec + rec), 4) if prec + rec else 0.0,
        "frame_fpr": round(fp / (fp + tn), 4) if fp + tn else 0.0,
        "frame_fnr": round(fn / (tp + fn), 4) if tp + fn else 0.0,
        "false_positive_frames_per_hour": fa,
        "false_alarms_per_hour": fa,   # legacy alias, frame-level semantics preserved
    }
