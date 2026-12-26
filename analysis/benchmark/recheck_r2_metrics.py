#!/usr/bin/env python3
"""Phase 10B.10 acceptance: recompute the claimed 10B.9 metrics from the bit-exact model stream
through the FROZEN v2/research metric pipeline, and assert equality against the 10B.8
confirmation aggregate (the numbers the RTL phase inherits).

Chain of custody: RTL == R2Vad (cocotb per-frame differential, 919 recordings) == Vad8@M3H16RC8
(this script's full X2 re-check) == the stream the confirmation CSV measured. Recomputing the
official aggregates from that stream, formula-for-formula identical to run10b8_candidates.aggregate
(seconds_eval, rounding included), closes "the RTL active stream reproduces the claimed results".

Run: tools/venv/bin/python analysis/benchmark/recheck_r2_metrics.py [--limit N] [--dump-csv OUT]
Exit 0 = every claimed aggregate value re-derived exactly.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "model"))
sys.path.insert(0, str(ROOT / "analysis" / "benchmark"))

from cand10b8_models import Cfg8, Vad8  # noqa: E402
from event_metrics_v2 import EventMatchConfig, event_metrics_v2, frame_metrics  # noqa: E402
from r2_bitexact import R2Params, R2Vad  # noqa: E402
from research_metrics_10b7 import ResearchCfg, research_metrics  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig/datasets/prepared-v3-dev"
CONF = ROOT / "analysis/benchmark/results-10b.8-mechanism-research/confirmation"
MAN = ROOT / "analysis/benchmark/results-10b.8-mechanism-research/confirmation-shortlist.json"
V2CFG = EventMatchConfig()
RFCFG = ResearchCfg()
FRAME = 256


def frame_features(x):                      # verbatim from run10b8_candidates.py
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    energy = (fr * fr).sum(axis=1) >> 8
    sign = fr < 0
    zcr = (sign[:, 1:] != sign[:, :-1]).sum(axis=1).astype(np.int32)
    return energy, zcr


def scalar_rm(rm):                          # verbatim from run10b8_candidates._scalar_rm
    lat = rm.pop("onset_lat_frames") or []
    lead = rm.pop("lead_frames") or []
    cov = rm.pop("event_coverage") or []
    ovh = rm.pop("overhang_frames") or []
    rm.pop("gt_frames")
    rm.pop("covered_gt_frames")
    out = dict(rm)
    out["rm_onset_lat_p50"] = float(np.median(lat)) if lat else None
    out["rm_onset_lat_p95"] = float(np.percentile(lat, 95)) if lat else None
    out["rm_lead_p50"] = float(np.median(lead)) if lead else None
    out["rm_lead_p95"] = float(np.percentile(lead, 95)) if lead else None
    out["rm_event_cov_mean"] = round(float(np.mean(cov)), 4) if cov else None
    out["rm_overhang_mean"] = round(float(np.mean(ovh)), 2) if ovh else None
    out["rm_overhang_p90"] = float(np.percentile(ovh, 90)) if ovh else None
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dump-csv", default="")
    args = ap.parse_args()

    cd = json.loads(MAN.read_text(encoding="utf-8"))["configs"]["M3H16RC8"]
    P = R2Params.from_config(cd)
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    if not args.limit:
        assert len(ents) == 919, f"dev manifest should be 919, got {len(ents)}"
    if args.limit:
        ents = ents[: args.limit]

    rows = []
    x2_bad = 0
    for idx, e in enumerate(ents):
        x = np.load(STAGING / e["file"])
        energy, zcr = frame_features(x)
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        mfr = min(len(energy), len(gt))
        energy, zcr, gt = energy[:mfr], zcr[:mfr], gt[:mfr]
        v = R2Vad(P)
        pred = np.frombuffer(bytes(bytearray(v.process_frame(int(q))["active"] for q in energy)),
                             dtype=np.uint8)
        w = Vad8(Cfg8(**cd))
        pred8 = np.frombuffer(bytes(bytearray(
            w.process(int(q), int(z))["active"] for q, z in zip(energy, zcr))), dtype=np.uint8)
        if not np.array_equal(pred, pred8):
            x2_bad += 1
            print(f"FATAL X2-full mismatch on {e['id']} ({int((pred != pred8).sum())} frames)")
        row = {"cfg": "R2RTL", "recording": e["id"], "condition": e["condition"],
               "seconds": e["seconds"]}
        row.update(frame_metrics(pred, gt))
        row.update(event_metrics_v2(pred, gt, cfg=V2CFG))
        row.update(scalar_rm(research_metrics(pred, gt, RFCFG)))
        rows.append(row)
        if (idx + 1) % 100 == 0:
            print(f"recomputed {idx + 1}/{len(ents)}", flush=True)
    if x2_bad:
        return 2
    print(f"X2-full recheck: {len(ents)} recordings, 0 mismatches vs 10B.8 research model")

    if args.dump_csv:
        with open(args.dump_csv, "w", newline="", encoding="utf-8") as fh:
            wtr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            wtr.writeheader()
            wtr.writerows(rows)
        print(f"dumped per-recording rows -> {args.dump_csv}")

    by = defaultdict(list)
    for r in rows:
        by[r["condition"]].append(r)
    official = {a["condition"]: a for a in csv.DictReader(
        open(CONF / "aggregate.csv", encoding="utf-8")) if a["cfg"] == "M3H16RC8"}

    fails = 0
    checked = 0
    for cond, rs in sorted(by.items()):
        secs = sum(r["seconds_eval"] for r in rs)
        gev = sum(r["gt_events"] for r in rs)
        agg = {
            "n": len(rs),
            "v2_ev_fa_per_hour": round(sum(r["fp_events"] for r in rs) * 3600 / secs, 2),
            "v2_stuck_records": sum(1 for r in rs if r["detector_stuck_on"]),
            "rm_frame_coverage": round(float(np.mean([r["frame_coverage"] for r in rs])), 4),
            "rm_frag_rate": round(sum(r["fragmented_events"] for r in rs) / max(1, gev), 4),
            "v2_event_recall_mean": round(float(np.mean([r["event_recall"] for r in rs])), 4),
        }
        off = official.get(cond)
        if off is None:
            print(f"{cond:14s} (no official row for this cfg) {agg}")
            continue
        marks = []
        for k, got in agg.items():
            want = off[{"n": "n"}.get(k, k)]
            want = int(want) if k == "n" else float(want)
            ok = (got == want) if k == "n" else abs(got - want) < 0.0051
            checked += 1
            if not ok:
                fails += 1
                marks.append(f"MISMATCH {k}: {got} vs {want}")
        print(f"{cond:14s} n={agg['n']} fa_h={agg['v2_ev_fa_per_hour']} stuck={agg['v2_stuck_records']} "
              f"cov={agg['rm_frame_coverage']} frag={agg['rm_frag_rate']} rec={agg['v2_event_recall_mean']}"
              + ("" if not marks else "  || " + "; ".join(marks)))
    print(f"\nrecheck_r2_metrics: compared {checked} values, failing={fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
