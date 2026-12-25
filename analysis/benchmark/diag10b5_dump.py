#!/usr/bin/env python3
"""Phase 10B.5 §3-§7 — one-pass diagnostics on prepared-v3-dev with the FROZEN baseline.

Recomputes, per mixed/clean recording (baseline pcm-default, frozen params; nothing modified):

§3 mixed failure taxonomy per GT event / recording:
   A  lead/inter-region activation straddling the GT onset (TP with negative onset latency)
   B  activation entirely before first GT onset (fp event in lead)
   C  delayed onset (TP with onset latency > 0)
   D  fragmentation: dropout inside a GT event (>=2 pred runs overlapping one GT, or
      pred coverage of GT span < 100% with internal gaps > merge_gap)
   E  GT event with no matching pred run (fn)
   counts + fractions, per SNR and background (noise/music).

§4 clean onset long tail: matched-event onset latencies, the 10 worst recordings with causes
   (gt onset frame energy vs threshold, confirmation frames, merge-into-previous, etc.).

§5 GT structure: for every clean recording the FIRST gt run position, pre-speech frame
   energies, and how many frames in [0.25, 0.35)*median (weak band) are GT-active.

§6 baseline mechanism: fraction of GT-speech frames with energy < ONSET_THRESH (explains
   frame recall), fraction of non-speech frames in noise/music with energy >= OFFSET_THRESH
   (explains stuck-on), plus run-length stats of pred on non-speech.

§7 ZCR feasibility for a stuck-on breaker: ZCR distributions on
   (a) pred-active & GT-inactive frames in noise-only/music-only (stuck-on frames),
   (b) GT-active speech frames (clean + mixed),
   (c) music-only GT-inactive frames — separability summary (medians, overlap fractions).

Outputs: results-10b.5-diagnostics/diagnostics.json + worst-clean-onset.csv +
         per-mixed-classification.csv
Run: tools/venv/bin/python analysis/benchmark/diag10b5_dump.py
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
sys.path.insert(0, str(REPO / "model"))

import run_benchmark_v2 as rb  # noqa: E402
from event_metrics_v2 import EventMatchConfig, event_metrics_v2, merge_runs, _runs  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-v3-dev"
OUT = REPO / "analysis" / "benchmark" / "results-10b.5-diagnostics"
FRAME = 256
CFG = EventMatchConfig()
ONSET_T, OFFSET_T = 1_000_000, 250_000


def feats(x):
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    energy = (fr * fr).sum(axis=1) >> 8
    sign = fr < 0
    zcr = (sign[:, 1:] != sign[:, :-1]).sum(axis=1).astype(np.int32)
    return energy, zcr


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    mixed_rows = []      # §3 per-recording classification counts
    clean_ev = []        # §4 (recording, gt idx, onset lat, cause dict)
    gt_struct = []       # §5 per clean recording
    mech = {"speech_frames": 0, "speech_below_onset": 0,
            "nonspeech_noise_frames": 0, "nonspeech_noise_above_offset": 0,
            "nonspeech_music_frames": 0, "nonspeech_music_above_offset": 0,
            "nonspeech_lead_frames": 0, "nonspeech_lead_above_offset": 0}
    zcr_stuck = {k: [] for k in ("noise-only", "music-only", "mixed-lead")}
    zcr_speech = {"clean": [], "mixed": []}
    energy_hist = {k: {"speech": [], "lead": [], "noise_only": [], "music_only": []} for k in ("e",)}

    for i, e in enumerate(ents):
        _, x = rb._load_array_and_hash(STAGING / e["file"])
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        energy, zcr = feats(x)
        pred = rb.pcm_default_predict(x)
        n = min(len(pred), len(gt))
        pred, gt = pred[:n].astype(bool), gt[:n].astype(bool)
        ev = event_metrics_v2(pred.astype(np.uint8), gt.astype(np.uint8), cfg=CFG)
        cond, snr = e["condition"], None
        bg = None
        if cond.startswith(("noise", "music")) and cond not in ("noise-only", "music-only"):
            bg, snr = cond[:5], int(cond[5:])
        gt_runs = [(a, b) for a, b in _runs(gt) if (b - a) >= CFG.min_event_frames]

        # mechanism + zcr accumulation
        if e["condition"] == "clean":
            mech["speech_frames"] += int(gt.sum())
            mech["speech_below_onset"] += int(np.sum(gt & (energy < ONSET_T)))
            if gt.any():
                zcr_speech["clean"].append(zcr[gt])
        elif cond == "noise-only":
            mech["nonspeech_noise_frames"] += n
            mech["nonspeech_noise_above_offset"] += int(np.sum(energy >= OFFSET_T))
            if pred.any():
                zcr_stuck["noise-only"].append(zcr[pred & ~gt])
            energy_hist["e"]["noise_only"].append(energy)
        elif cond == "music-only":
            mech["nonspeech_music_frames"] += n
            mech["nonspeech_music_above_offset"] += int(np.sum(energy >= OFFSET_T))
            if pred.any():
                zcr_stuck["music-only"].append(zcr[pred & ~gt])
            energy_hist["e"]["music_only"].append(energy)
        elif bg:
            lead = e["mix"]["lead_samples"] // FRAME
            mech["nonspeech_lead_frames"] += lead + e["mix"]["tail_samples"] // FRAME
            mech["nonspeech_lead_above_offset"] += int(np.sum(energy[:lead] >= OFFSET_T)) + int(np.sum(energy[len(gt) - (e["mix"]["tail_samples"] // FRAME):] >= OFFSET_T))
            if (pred & ~gt).any():
                zcr_stuck["mixed-lead"].append(zcr[pred & ~gt])
            if gt.any():
                zcr_speech["mixed"].append(zcr[gt])
            energy_hist["e"]["lead"].append(energy[:lead])

        # §3 classification for mixed
        if bg:
            lead = e["mix"]["lead_samples"] // FRAME
            first_gt = gt_runs[0][0] if gt_runs else n
            # merged pred runs (same treatment as metrics)
            runs = merge_runs(_runs(pred), CFG.merge_gap_frames)
            runs = [(a, b) for a, b in runs if (b - a) >= CFG.min_pred_event_frames]
            cls = {"A": 0, "B": 0, "C": 0, "D": 0, "E": 0, "T": 0}
            matched_runs = set()
            for (ga, gb) in gt_runs:
                # candidate pred runs overlapping this GT event with sufficient overlap
                cands = []
                for k, (pa, pb) in enumerate(runs):
                    o = min(gb, pb) - max(ga, pa)
                    if o > 0 and o >= max(1, math.ceil(CFG.overlap_ratio * min(gb - ga, pb - pa))):
                        cands.append((k, o, pa, pb))
                if not cands:
                    cls["E"] += 1
                    continue
                # best overlap (mirror metric's max-overlap choice among unmatched ideally;
                # for classification purposes best-overall is adequate)
                k, o, pa, pb = max(cands, key=lambda t: t[1])
                matched_runs.add(k)
                if pa < ga:
                    cls["A"] += 1
                elif pa > ga:
                    cls["C"] += 1
                else:
                    cls["T"] += 1
                # D: fragmentation = >1 distinct merged pred run overlaps this GT event
                #    (runs are already merged at merge_gap, so separate overlapping runs imply
                #     an internal dropout > merge_gap)
                if len(cands) >= 2:
                    cls["D"] += 1
            # B: unmatched pred runs entirely before first gt onset
            b_runs = 0
            for k, (pa, pb) in enumerate(runs):
                if k not in matched_runs and pb <= first_gt:
                    b_runs += 1
            mixed_rows.append({"id": e["id"], "condition": cond, "bg": bg, "snr": snr,
                                "gt_events": len(gt_runs), **cls, "B": b_runs,
                                "fp_events": ev["fp_events"], "fn_events": ev["fn_events"],
                                "tp_events": ev["tp_events"],
                                "lead_frames": lead, "first_gt": first_gt})

        # §4 clean onset latencies with causes
        if e["condition"] == "clean":
            runs = merge_runs(_runs(pred), CFG.merge_gap_frames)
            runs = [(a, b) for k, (a, b) in enumerate(runs) if (b - a) >= CFG.min_pred_event_frames]
            for (ga, gb) in gt_runs:
                best = None
                for (pa, pb) in runs:
                    o = min(gb, pb) - max(ga, pa)
                    if o > 0 and o >= max(1, math.ceil(CFG.overlap_ratio * min(gb - ga, pb - pa))):
                        if best is None or o > best[1]:
                            best = ((pa, pb), o)
                if best is None:
                    continue
                (pa, pb), o = best
                lat = (pa - ga) * FRAME / 16.0
                cause = {
                    "rec": e["id"], "gt_start": ga, "gt_end": gb, "pred_start": pa,
                    "onset_lat_ms": round(float(lat), 1),
                    "gt_len_frames": gb - ga,
                    "energy_at_gt_onset": int(energy[ga]), "energy_10_before": [int(v) for v in energy[max(0, ga - 10):ga]],
                    "below_onset_thresh_at_onset": bool(energy[ga] < ONSET_T),
                    "prev_pred_run_ends": int(max([pb2 for pa2, pb2 in runs if pb2 <= pa], default=-1)),
                    "gap_from_prev_run": int(pa - max([pb2 for pa2, pb2 in runs if pb2 <= pa], default=pa)),
                }
                clean_ev.append(cause)

        # §5 gt structure (first run position, weak band)
        if e["condition"] == "clean":
            r = np.sqrt((x[: n * FRAME].reshape(n, FRAME).astype(np.float64) ** 2).mean(axis=1)) if n else np.zeros(0)
            med = float(np.median(r)) if len(r) else 0.0
            lab = gt.astype(np.uint8)
            weakband = int(np.sum((lab == 1) & (r >= 0.25 * med) & (r < 0.35 * med))) if med > 0 else 0
            gt_struct.append({"id": e["id"], "first_run": int(gt_runs[0][0]) if gt_runs else None,
                              "first_gt_energy": int(energy[gt_runs[0][0]]) if gt_runs else None,
                              "frames_before_first_gt": int(gt_runs[0][0]) if gt_runs else n,
                              "weak_band_frames": weakband, "active_frames": int(lab.sum()),
                              "speech_fraction": e["speech_fraction"]})

        if i % 200 == 0:
            print(f"{i}/{len(ents)}", flush=True)

    # ---- aggregate §3 ----
    by = {}
    for r in mixed_rows:
        k = f"{r['bg']}{r['snr']}"
        a = by.setdefault(k, {"gt_events": 0, "A": 0, "B": 0, "C": 0, "D": 0, "E": 0, "T": 0,
                              "fp_events": 0, "fn_events": 0, "tp_events": 0, "recs": 0,
                              "recs_with_B": 0, "recs_cross_onset": 0})
        a["gt_events"] += r["gt_events"]; a["recs"] += 1
        for c in "ABCDET":
            a[c] += r[c]
        a["fp_events"] += r["fp_events"]; a["fn_events"] += r["fn_events"]; a["tp_events"] += r["tp_events"]
        if r["B"]:
            a["recs_with_B"] += 1
        if r["A"]:
            a["recs_cross_onset"] += 1
    for k, a in by.items():
        g = max(1, a["gt_events"])
        a["fractions"] = {c: round(a[c] / g, 4) for c in "ABCDET"}

    # ---- aggregate §4 ----
    lats = [c["onset_lat_ms"] for c in clean_ev]
    arr = np.array(lats)
    tail = sorted(clean_ev, key=lambda c: -c["onset_lat_ms"])[:12]
    onset_stats = {
        "n_events": len(arr),
        "mean": round(float(arr.mean()), 1), "median": round(float(np.median(arr)), 1),
        "p90": round(float(np.percentile(arr, 90)), 1), "p95": round(float(np.percentile(arr, 95)), 1),
        "worst": round(float(arr.max()), 1),
        "negative_count": int((arr < 0).sum()), "zero_count": int((arr == 0).sum()),
        "below_onset_thresh_at_gt_onset": int(sum(1 for c in clean_ev if c["below_onset_thresh_at_onset"])),
        "cause_counts": {
            "energy_below_onset_at_gt_onset": int(sum(1 for c in clean_ev if c["below_onset_thresh_at_onset"])),
            "gt_onset_shorter_than_3_confirm": int(sum(1 for c in clean_ev if c["gt_len_frames"] < 3)),
        },
    }
    with open(OUT / "worst-clean-onset.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(tail[0].keys()))
        w.writeheader(); w.writerows(tail)

    # ---- aggregate §5 ----
    g5 = {"n": len(gt_struct),
          "first_run_p10_p50_p90": [int(np.percentile([g["first_run"] for g in gt_struct], p)) for p in (10, 50, 90)],
          "first_gt_energy_below_onset": int(sum(1 for g in gt_struct if g["first_gt_energy"] < ONSET_T)),
          "weak_band_total_over_active": round(sum(g["weak_band_frames"] for g in gt_struct) / max(1, sum(g["active_frames"] for g in gt_struct)), 4)}

    # ---- aggregate §6 ----
    mech_s = {
        "speech_frames": mech["speech_frames"],
        "speech_below_ONSET_THRESH": mech["speech_below_onset"],
        "speech_below_ONSET_FRAC": round(mech["speech_below_onset"] / max(1, mech["speech_frames"]), 4),
        "noise_nonspeech_frames": mech["nonspeech_noise_frames"],
        "noise_above_OFFSET_THRESH_FRAC": round(mech["nonspeech_noise_above_offset"] / max(1, mech["nonspeech_noise_frames"]), 4),
        "music_above_OFFSET_THRESH_FRAC": round(mech["nonspeech_music_above_offset"] / max(1, mech["nonspeech_music_frames"]), 4),
        "mixed_lead_above_OFFSET_FRAC": round(mech["nonspeech_lead_above_offset"] / max(1, mech["nonspeech_lead_frames"]), 4),
    }

    # ---- aggregate §7 ----
    def zstats(d):
        out = {}
        for k, arrs in d.items():
            if not arrs:
                out[k] = None; continue
            v = np.concatenate(arrs)
            out[k] = {"n": int(len(v)), "p10": int(np.percentile(v, 10)), "p50": int(np.percentile(v, 50)),
                      "p90": int(np.percentile(v, 90)), "mean": round(float(v.mean()), 1)}
        return out
    zs, zp = zstats(zcr_stuck), zstats(zcr_speech)
    sep = None
    if zcr_stuck.get("noise-only") and zcr_speech.get("clean"):
        # separability: fraction of stuck frames below clean p10, and clean above stuck p90
        v_stuck = np.concatenate(zcr_stuck["noise-only"])
        v_clean = np.concatenate(zcr_speech["clean"])
        sep = {"stuck_below_clean_p10": round(float(np.mean(v_stuck < np.percentile(v_clean, 10))), 4),
               "clean_above_stuck_p90": round(float(np.mean(v_clean > np.percentile(v_stuck, 90))), 4)}

    result = {
        "mixed_taxonomy_by_condition": by,
        "mixed_totals": {c: sum(r[c] for r in mixed_rows) for c in "ABCDET"},
        "clean_onset": onset_stats,
        "gt_structure": g5,
        "mechanism": mech_s,
        "zcr": {"stuck_or_false_active": zs, "speech": zp, "separability_noise_vs_clean": sep},
    }
    (OUT / "diagnostics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    with open(OUT / "per-mixed-classification.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(mixed_rows[0].keys())); w.writeheader(); w.writerows(mixed_rows)
    print(json.dumps(result, indent=2)[:3000])
    print("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
