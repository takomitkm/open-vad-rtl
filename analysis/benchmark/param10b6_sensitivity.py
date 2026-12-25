#!/usr/bin/env python3
"""Phase 10B.6 §2 — energy-threshold sensitivity: frame-level separation, temporal continuity,
event-level effect, kept strictly separate (spec §2.1).

Reads prepared-v3-dev energies once (read-only; frozen code imported, never modified).

Layer 1  frame-level: P(E >= ONSET_T) per class over a threshold ladder; same for OFFSET_T;
         ROC-style "separation margin" = ONSET_T at which speech frame below-rate == non-speech
         frame above-rate is impossible if class histograms do not permit it — report the ladder.
Layer 2  temporal continuity: for each class, distribution of consecutive-frame RUNS above/below
         a threshold (speech-active run lengths vs noise/music above-run lengths) and the
         "release opportunity" metric: in music/noise-only recordings, fraction of time in
         below-OFFSET_T runs of length >= OFFSET_FRAMES (how often the FSM COULD exit).
Layer 3  event-level: reuse aggregate.csv from the envelope run if present; else note.

SNR stratification: per mixed condition (noise20..music0) histograms and rates.

Output: analysis/benchmark/results-10b.6-parameter-envelope/sensitivity.json (+ csv tables)
Run: tools/venv/bin/python analysis/benchmark/param10b6_sensitivity.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
from event_metrics_v2 import EventMatchConfig  # noqa: E402  (frozen; matching rules only)

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-v3-dev"
OUT = REPO / "analysis" / "benchmark" / "results-10b.6-parameter-envelope"
FRAME = 256
SR = 16000
LADDER = [1_000, 3_000, 10_000, 30_000, 65_536, 100_000, 250_000, 300_000, 1_000_000,
          3_000_000, 10_000_000, 30_000_000, 100_000_000, 268_435_456]   # 2^18 steps x2..x3 + 2^28
CFG = EventMatchConfig()


def load():
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    data = {}
    for e in ents:
        x = np.load(STAGING / e["file"])
        n = len(x) // FRAME
        fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
        e_ = (fr * fr).sum(axis=1) >> 8
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        m = min(len(e_), len(gt))
        data.setdefault(e["condition"], []).append((e["id"], e_[:m], gt[:m]))
    return data


def runs_above(arr, t):
    r = []
    n = len(arr)
    i = 0
    while i < n:
        if arr[i] >= t:
            j = i
            while j < n and arr[j] >= t:
                j += 1
            r.append((i, j))
            i = j
        else:
            i += 1
    return r


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    data = load()
    cls_map = {"speech_clean": data["clean"], "noise_only": data["noise-only"],
               "music_only": data["music-only"]}
    for c in ("noise20", "noise10", "noise5", "noise0", "music20", "music10", "music5", "music0"):
        cls_map[f"mixed_{c}"] = data[c]

    # concat frames per class (cap music at 4M frames)
    frames = {}
    gts = {}
    for k, lst in cls_map.items():
        E = np.concatenate([e for _, e, _ in lst])
        G = np.concatenate([g for _, _, g in lst])
        frames[k] = E
        gts[k] = G

    speech = frames["speech_clean"][gts["speech_clean"] == 1]
    nonspeech_clean = frames["speech_clean"][gts["speech_clean"] == 0]
    result = {"ladder_frame_level": [], "ladder_event_note": "see aggregate.csv",
              "class_stats": {k: {"n_frames": int(len(v)),
                                  "p05": int(np.percentile(v, 5)), "p25": int(np.percentile(v, 25)),
                                  "p50": int(np.percentile(v, 50)), "p75": int(np.percentile(v, 75)),
                                  "p95": int(np.percentile(v, 95))}
                              for k, v in frames.items()}}

    for t in LADDER:
        result["ladder_frame_level"].append({
            "threshold": t,
            "speech_clean_below": round(float(np.mean(speech < t)), 4),          # missed speech frames
            "speech_clean_above": round(float(np.mean(speech >= t)), 4),
            "noise_only_above": round(float(np.mean(frames["noise_only"] >= t)), 4),
            "music_only_above": round(float(np.mean(frames["music_only"] >= t)), 4),
            "clean_nongt_above": round(float(np.mean(nonspeech_clean >= t)), 6),  # intra-clean false trigger
            "mixed_lead_above": None,
        })
    # SNR-stratified above-rates for lead/tail and speech windows
    snr_tab = {}
    for k, lst in cls_map.items():
        if not k.startswith("mixed_"):
            continue
        lead_ge = []
        sp_ge = []
        for t in (30_000, 100_000, 250_000, 1_000_000):
            lg, sg = [], []
            for rid, e_, g in lst:
                # lead = first 125 frames (2 s) by construction
                lg.append(e_[:125])
                sg.append(e_[g == 1])
            lead_ge.append(round(float(np.mean(np.concatenate(lg) >= t)), 4))
            sp_ge.append(round(float(np.mean(np.concatenate(sg) >= t)), 4))
        snr_tab[k] = {f"above@{t}": v for t, v in zip((30_000, 100_000, 250_000, 1_000_000), lead_ge)}
        snr_tab[k]["speech_above@"] = dict(zip(("30k", "100k", "250k", "1M"), sp_ge))
    result["snr_layers"] = snr_tab

    # Layer 2: temporal continuity — below-OFFSET_T run lengths in noise/music (release opportunity)
    layer2 = {}
    for cname in ("noise_only", "music_only"):
        row = {}
        for t in (10_000, 30_000, 100_000, 250_000, 300_000, 1_000_000):
            opp = []
            below_frac = []
            for rid, e_, g in cls_map[cname]:
                below = e_ < t
                below_frac.append(float(below.mean()))
                # runs of consecutive below-threshold frames = release opportunities for the FSM
                gaps = []
                n = len(below)
                i = 0
                while i < n:
                    if below[i]:
                        j = i
                        while j < n and below[j]:
                            j += 1
                        gaps.append(j - i)
                        i = j
                    else:
                        i += 1
                opp.append(max(gaps, default=0))
            row[f"below@{t}"] = {
                "mean_below_frac": round(float(np.mean(below_frac)), 4),
                "max_gap_frames_p50": int(np.median(opp)),
                "max_gap_frames_p90": int(np.percentile(opp, 90)),
                "recs_with_gap_ge3": int(sum(1 for v in opp if v >= 3)),
                "recs_with_gap_ge5": int(sum(1 for v in opp if v >= 5)),
                "recs_with_gap_ge10": int(sum(1 for v in opp if v >= 10)),
                "recs_with_gap_ge20": int(sum(1 for v in opp if v >= 20)),
                "recs_with_gap_ge40": int(sum(1 for v in opp if v >= 40)),
            }
        layer2[cname] = row
    result["release_opportunity"] = layer2

    # speech gap structure (can we break runs without hurting continuity): intra-clean gaps
    gaps_clean = []
    for rid, e_, g in cls_map["speech_clean"]:
        active = g == 1
        n = len(active)
        i = 0
        while i < n:
            if not active[i]:
                j = i
                while j < n and not active[j]:
                    j += 1
                gaps_clean.append(j - i)
                i = j
            else:
                i += 1
    result["clean_gt_gap_frames"] = {"n": len(gaps_clean),
                                     "p50": int(np.median(gaps_clean)),
                                     "p90": int(np.percentile(gaps_clean, 90)),
                                     "gap_ge3": sum(1 for v in gaps_clean if v >= 3),
                                     "gap_ge5": sum(1 for v in gaps_clean if v >= 5)}

    (OUT / "sensitivity.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    # csv ladder
    with open(OUT / "sensitivity-ladder.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(result["ladder_frame_level"][0].keys()))
        w.writeheader()
        w.writerows(result["ladder_frame_level"])
    print("class stats:")
    for k, v in result["class_stats"].items():
        print(f"  {k:16s} {v}")
    print("ladder rows:")
    for r in result["ladder_frame_level"]:
        print(f"  T={r['threshold']:>9} speechBelow={r['speech_clean_below']:.3f} noiseAbove={r['noise_only_above']:.3f} musicAbove={r['music_only_above']:.3f} cleanNongtAbove={r['clean_nongt_above']:.5f}")
    print("release opportunity music_only:")
    for t, v in layer2["music_only"].items():
        print(f"  {t}: gap>=5 recs {v['recs_with_gap_ge5']}/100, p90 gap {v['max_gap_frames_p90']}")
    print("release opportunity noise_only:")
    for t, v in layer2["noise_only"].items():
        print(f"  {t}: gap>=5 recs {v['recs_with_gap_ge5']}/99, p90 gap {v['max_gap_frames_p90']}")
    print("DONE sensitivity")
    return 0


if __name__ == "__main__":
    sys.exit(main())
