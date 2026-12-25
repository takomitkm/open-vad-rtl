"""Phase 10B.7 §2 — research metrics (RM-10b.7-v1). ADDITIVE ONLY.

The frozen metric stack (analysis/benchmark/event_metrics_v2.py, SHA 3ee959e1...) is NOT
modified, renamed, or reinterpreted: it remains the historical-compatibility view and every
research run emits it side by side. This module adds the outcome-class metrics required by the
10B.7 spec, computed per GT event (>= min_event_frames) on the same 16 ms frame grid, with
predicted runs merged across gaps <= merge_gap_frames (same convention) and short runs dropped
(same convention). Definitions (docs/phase-10b.7-research-metrics.md):

ONSET (pre-onset activation is NEVER rewarded as negative latency):
  pre_active   : pred already active at the GT onset frame (run start < ga)  -> counted, lead
                 duration recorded; NOT an onset-latency sample.
  at_onset     : run starts exactly at ga.
  in_window    : first run start ps with ga < ps - ga <= onset_window_frames -> latency sample.
  late_or_miss : no run start within the window (may still be covered later by a pre-existing
                 run; coverage is measured separately).

COVERAGE (frame- and event-level, latch-proof):
  frame_coverage          : Σ(gt frames ∩ pred) / Σ gt frames.
  per_event_coverage      : overlap of event span with union of ANY pred runs / event length.
  uncovered_events        : events with per-event coverage == 0.
  run_over_multiple_events: events whose covering run(s) also cover another GT event.
  pred_runs_per_gt_event  : per recording n_merged_pred_runs / n_gt_events.

SEGMENTATION:
  runs_per_event          : merged pred runs overlapping the event (1 = contiguous).
  fragmented_events       : runs_per_event >= 2 (internal dropout releases).
  intra_speech_false_releases : total (runs_per_event - 1) over events.
  gap_release_stats       : inter-GT gaps of length >= min_gap_frames: fraction where pred
                            actually went inactive inside the gap (hangover behaviour), and the
                            fraction where a re-entry happened within reentry_window.

RELEASE / BACKGROUND:
  bg_false_active_frames / false_active_ratio, longest_false_run_frames, stuck_on (same numeric
  definitions as v2, recomputed independently),
  bg_false_events (merged runs on non-speech >= min_pred_event_frames and overlapping no GT),
  reactivation_after_release_rate : among GT events with a detected in-window/at/pre onset, the
  fraction of the detector's releases on NON-speech followed by a new activation within
  reentry_window_frames (F4 re-latch measure),
  overhang (release latency at speech end): for events where pred was active at gt_end-1, frames
  between gt_end and pred going inactive (bounded scan; capped value when never released).

All rates use per-recording values; aggregations live in run_experiments. GT limitation note:
music/noise frames are all-non-speech by CATEGORY; sung speech in music cannot be separated on
this data — background metrics therefore measure the DATA-DEFINED task, not human-perceived
misrecognition (spec §2.5; see docs).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

FRAME = 256
SR = 16000


@dataclass
class ResearchCfg:
    min_event_frames: int = 3
    merge_gap_frames: int = 5
    min_pred_event_frames: int = 3
    onset_window_frames: int = 20        # 320 ms == v2 onset_tol_ms
    min_gap_frames: int = 3
    reentry_window_frames: int = 16      # 256 ms
    stuck_on_min_nonspeech: int = 30
    stuck_on_frac: float = 0.5
    overhang_cap_frames: int = 250       # 4 s scan cap; capped events flagged separately


def _runs(mask):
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


def _merge(runs, gap):
    if not runs:
        return []
    m = [list(runs[0])]
    for a, b in runs[1:]:
        if a - m[-1][1] <= gap:
            m[-1][1] = b
        else:
            m.append([a, b])
    return m


def research_metrics(pred, gt, cfg: ResearchCfg | None = None) -> dict:
    cfg = cfg or ResearchCfg()
    n = min(len(pred), len(gt))
    p = np.asarray(pred)[:n].astype(bool)
    g = np.asarray(gt)[:n].astype(bool)
    r = {
        "frames_eval": n,
        "gt_frames": int(g.sum()), "covered_gt_frames": int((g & p).sum()),
        "frame_coverage": 0.0,
        "gt_events": 0, "pre_active": 0, "at_onset": 0, "in_window": 0,
        "late_or_miss": 0, "uncovered_events": 0, "multi_event_run_events": 0,
        "fragmented_events": 0, "intra_speech_false_releases": 0,
        "onset_lat_frames": [], "lead_frames": [], "event_coverage": [],
        "overhang_frames": [], "overhang_capped": 0,
        "gaps_ge_min": 0, "gaps_released": 0, "gaps_reentered": 0,
        "bg_false_runs": 0, "bg_false_frames": 0, "bg_longest_false_run": 0,
        "stuck_on": False, "pred_runs": 0, "runs_per_gt_event": None,
        "reentry_pairs": 0, "reentry_fast": 0,
    }
    if n == 0:
        return r
    if g.any():
        r["frame_coverage"] = round(r["covered_gt_frames"] / r["gt_frames"], 4)

    gt_events = [(a, b) for a, b in _runs(g) if (b - a) >= cfg.min_event_frames]
    pr = _merge(_runs(p), cfg.merge_gap_frames)
    pr_kept = [(a, b) for a, b in pr if (b - a) >= cfg.min_pred_event_frames]
    r["pred_runs"] = len(pr_kept)

    def covering_runs(a, b):
        return [(pa, pb) for pa, pb in pr if min(b, pb) - max(a, pa) > 0]

    for (ga, gb) in gt_events:
        r["gt_events"] += 1
        cov_runs = covering_runs(ga, gb)
        # coverage (union over event span)
        if cov_runs:
            union = np.zeros(gb - ga, dtype=bool)
            for pa, pb in cov_runs:
                s, e = max(0, pa - ga), min(gb - ga, pb - ga)
                union[s:e] = True
            ec = float(union.sum()) / (gb - ga)
        else:
            ec = 0.0
        r["event_coverage"].append(round(ec, 4))
        if ec == 0.0:
            r["uncovered_events"] += 1
        # runs touching this event (fragmentation)
        if len(cov_runs) >= 2:
            r["fragmented_events"] += 1
            r["intra_speech_false_releases"] += len(cov_runs) - 1
        # multi-event spanning runs
        others = [(a, b) for (a, b) in gt_events if (a, b) != (ga, gb)]
        spanned = False
        for pa, pb in cov_runs:
            if any(min(b, pb) - max(a, pa) > 0 for (a, b) in others):
                spanned = True
                break
        if spanned:
            r["multi_event_run_events"] += 1
        # onset outcome class: which kept run (if any) contains the GT onset frame?
        starts = [pa for pa, pb in pr_kept]
        containing = [pa for pa, pb in pr_kept if pa <= ga < pb]
        if containing:
            ps = max(containing)
            if ps < ga:
                r["pre_active"] += 1
                r["lead_frames"].append(ga - ps)
            else:
                r["at_onset"] += 1
        else:
            nxt = [pa for pa in starts if pa > ga]
            first_after = min(nxt) if nxt else None
            if first_after is not None and first_after - ga <= cfg.onset_window_frames:
                r["in_window"] += 1
                r["onset_lat_frames"].append(first_after - ga)
            else:
                r["late_or_miss"] += 1
        # overhang: frames pred stays active past the GT event end (0 = released immediately)
        if gb - 1 < n and p[gb - 1]:
            off = _runs(p[gb:]) if gb < n else []
            k = (off[0][1] - off[0][0]) if (off and off[0][0] == 0) else 0
            if k >= cfg.overhang_cap_frames:
                r["overhang_capped"] += 1
            r["overhang_frames"].append(min(k, cfg.overhang_cap_frames))

    if gt_events and pr_kept:
        r["runs_per_gt_event"] = round(len(pr_kept) / len(gt_events), 4)

    # gap behaviour (inter-GT-event idle gaps; runs unfiltered — short runs still bound gaps)
    gt_runs = _runs(g)
    if len(gt_runs) >= 2:
        for (a1, b1), (a2, b2) in zip(gt_runs, gt_runs[1:]):
            glen = a2 - b1
            if glen < cfg.min_gap_frames:
                continue
            r["gaps_ge_min"] += 1
            seg = p[b1:a2]
            if (~seg).any():
                r["gaps_released"] += 1
                # reentered: a pred run starting inside gap after an in-gap inactive frame,
                # within reentry window of the release
                zero_idx = int(np.argmax(~seg))
                after = seg[zero_idx:]
                on_idx = int(np.argmax(after)) if after.any() else -1
                if 0 < on_idx <= cfg.reentry_window_frames:
                    r["gaps_reentered"] += 1

    # background false activity (non-speech frames & runs)
    ns = ~g
    if ns.any():
        bfr = _merge(_runs(p & ns), cfg.merge_gap_frames)
        r["bg_false_runs"] = int(sum(1 for a, b in bfr if (b - a) >= cfg.min_pred_event_frames))
        r["bg_false_frames"] = int((p & ns).sum())
        r["bg_longest_false_run"] = int(max((b - a for a, b in _runs(p & ns)), default=0))
        if int(ns.sum()) >= cfg.stuck_on_min_nonspeech:
            r["stuck_on"] = bool(r["bg_longest_false_run"] >= cfg.stuck_on_frac * int(ns.sum()))
        # re-latch among consecutive bg false runs
        big = [(a, b) for a, b in bfr if (b - a) >= cfg.min_pred_event_frames]
        for (a1, b1), (a2, b2) in zip(big, big[1:]):
            gap = a2 - b1
            if 0 < gap:
                r["reentry_pairs"] += 1
                if gap <= cfg.reentry_window_frames:
                    r["reentry_fast"] += 1
    r["false_active_ratio"] = round(r["bg_false_frames"] / int(ns.sum()), 4) if ns.any() else 0.0
    return r
