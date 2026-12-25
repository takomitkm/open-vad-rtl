#!/usr/bin/env python3
"""Phase 10B.6 4 - parameter stability analysis from per-recording.csv (read-only).

Per-recording event-recall dispersion, per-SNR spread, neighbour-perturbation sensitivity.
Output: results-10b.6-parameter-envelope/stability.json
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

OUT = Path("/home/takomi/workspace/open-vad-rtl/analysis/benchmark/results-10b.6-parameter-envelope")
MIXED = [f"{bg}{s}" for bg in ("noise", "music") for s in (20, 10, 5, 0)]
KEY = ["S1_1000000_250000", "S1_1000000_1000", "S1_100000_1000", "S1_10000_1000",
       "S2_300000_1000_1_40", "S3_150000_1000_1_20", "S3_150000_1000_1_40"]

rows = list(csv.DictReader(open(OUT / "per-recording.csv", encoding="utf-8")))
per_cfg = defaultdict(list)
for r in rows:
    per_cfg[r["cfg"]].append(r)


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def params(cid):
    p = [int(x) for x in cid.split("_")[1:]]
    if len(p) == 2:
        p += [3, 5]
    return p


res = {}
for cid in KEY:
    rs = per_cfg[cid]
    if not rs:
        continue
    by_cond = defaultdict(list)
    for r in rs:
        by_cond[r["condition"]].append(r)
    d = {}
    for c, lst in by_cond.items():
        er = [f(x["event_recall"]) for x in lst]
        fp = [f(x["fp_events"]) for x in lst]
        cov = []
        for x in lst:
            g = f(x["gt_events"])
            if g:
                cov.append(f(x["covered_gt"]) / g)
        n = len(lst)
        d[c] = {"n": n,
                "evt_recall_mean": round(float(np.mean(er)), 4),
                "evt_recall_p10_p50_p90": [round(float(np.percentile(er, p)), 4) for p in (10, 50, 90)],
                "evt_recall_std": round(float(np.std(er)), 4),
                "coverage_mean": round(float(np.mean(cov)), 4) if cov else None,
                "fp_per_rec_mean": round(float(np.mean(fp)), 3)}
    ers = [d.get(c, {}).get("evt_recall_mean") for c in MIXED]
    ers = [v for v in ers if v is not None]
    res[cid] = {"per_condition": d,
                "mixed_evtrecall_snr_spread": round(float(max(ers) - min(ers)), 4) if ers else None}

agg = list(csv.DictReader(open(OUT / "aggregate.csv", encoding="utf-8")))
A = {(r["cfg"], r["condition"]): r for r in agg}
sens = {}
for cid in KEY:
    ot, ft, on, off = params(cid)
    neigh = {}
    for other in per_cfg:
        if other == cid:
            continue
        po, pf, pn, pff = params(other)
        if sum([po != ot, pf != ft, pn != on, pff != off]) != 1:
            continue
        k1, k2 = (cid, "clean"), (other, "clean")
        if k1 not in A or k2 not in A:
            continue
        d_er = abs(float(A[k1]["event_recall_mean"]) - float(A[k2]["event_recall_mean"]))
        m1, m2 = (cid, "music-only"), (other, "music-only")
        d_fa = None
        if m1 in A and m2 in A:
            a, b = A[m1]["false_events_per_hour_pooled"], A[m2]["false_events_per_hour_pooled"]
            if a and b:
                d_fa = round(abs(float(a) - float(b)), 2)
        neigh[other] = {"d_evt_recall_clean": round(d_er, 4), "d_music_FA_per_h": d_fa}
    vals = [v["d_evt_recall_clean"] for v in neigh.values()]
    sens[cid] = {"n_neighbours": len(neigh),
                 "evt_recall_clean_delta_mean": round(float(np.mean(vals)), 4) if vals else None,
                 "evt_recall_clean_delta_max": round(float(np.max(vals)), 4) if vals else None,
                 "detail": dict(sorted(neigh.items(), key=lambda kv: -kv[1]["d_evt_recall_clean"])[:5])}
res["_perturbation"] = sens

(OUT / "stability.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
print("wrote stability.json")
for cid in KEY:
    if cid in res:
        cl = res[cid]["per_condition"].get("clean", {})
        print(cid, "clean evtR p10/50/90", cl.get("evt_recall_p10_p50_p90"),
              "mixed spread", res[cid]["mixed_evtrecall_snr_spread"])
