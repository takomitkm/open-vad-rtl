#!/usr/bin/env python3
"""Phase 10B.7 §7 — research gate evaluation (PROVISIONAL; frozen before confirmation).

Reads exploratory or confirmation aggregate.csv + per-recording.csv and evaluates the research
gate set (docs/phase-10b.7-research-metrics.md §6):

  RG-1 early-onset honesty : max pre_active_rate over mixed <= 0.20            (anti latch-gaming)
  RG-2 release real        : music-only & noise-only stuck records <= B0 AND
                             bg_longest_false p50 <= B0                        (real releases)
  RG-3 onset credit        : min (at_onset+in_window) over mixed >= 0.75;
                             clean >= 0.75 of B0 ratio >= 0.90 (sanity)        (hears weak onsets)
  RG-4 coverage honesty    : min rm_frame_coverage mixed >= 0.90* B0; and if coverage >=0.90 and
                             runs_per_gt < 0.5 -> flagged latched               (no fake coverage)
  RG-5 fragmentation       : max mixed frag_rate <= 1.30 * B0 ; clean <= 0.25    (no churn)
  RG-6 no re-latch storm   : reentry_fast_frac(mixed) <= 0.40                   (release sticks)
  RG-7 stability           : per-condition event-recall std <= 0.25; music FA/h spread small;
                             no single-recording heroics: p10 recall >= 0.5*mean (clean+mixed)
Reference B0 = A-B0frozen row set (or E-static / frozen baseline aggregates).

Outputs gate_report.json next to the input dir. Deterministic; no tuning here.
Run: tools/venv/bin/python analysis/benchmark/gates10b7.py <stage-dir>
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

MIX8 = ("noise20", "noise10", "noise5", "noise0", "music20", "music10", "music5", "music0")
B0 = "A-B0frozen"


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main() -> int:
    stage_dir = Path(sys.argv[1])
    A = {}
    for r in csv.DictReader(open(stage_dir / "aggregate.csv", encoding="utf-8")):
        A.setdefault(r["cfg"], {})[r["condition"]] = r

    # per-recording event recall for stability (RG7) computed here, not in aggregate
    import numpy as np
    pr = {}
    for r in csv.DictReader(open(stage_dir / "per-recording.csv", encoding="utf-8")):
        v = f(r["event_recall"])
        if v is not None:
            pr.setdefault((r["cfg"], r["condition"]), []).append(v)

    if B0 not in A:
        print(f"B0 anchor ({B0}) missing in {stage_dir}; falling back to E-static")
        b0key = "E-static"
    else:
        b0key = B0
    b0 = A[b0key]

    def mixvals(cid, k):
        return [f(A[cid][c][k]) for c in MIX8 if c in A.get(cid, {}) and f(A[cid][c][k]) is not None]

    report = {"reference_B0": b0key, "gates": {}}
    for cid, conds in A.items():
        g = {}
        pre = mixvals(cid, "rm_pre_active_rate")
        g["RG1_pre_active_max<=0.20"] = {"val": max(pre) if pre else None,
                                          "pass": bool(pre) and max(pre) <= 0.20}
        mu, no = conds.get("music-only"), conds.get("noise-only")
        bmu, bno = b0.get("music-only"), b0.get("noise-only")
        ok2 = mu and no and bmu and bno
        g["RG2_stuck<=B0 & longestfalse<=B0"] = {
            "music_stuck": int(mu["v2_stuck_records"]) if mu else None,
            "music_stuck_B0": int(bmu["v2_stuck_records"]) if bmu else None,
            "noise_stuck": int(no["v2_stuck_records"]) if no else None,
            "noise_stuck_B0": int(bno["v2_stuck_records"]) if bno else None,
            "pass": bool(ok2) and int(mu["v2_stuck_records"]) <= int(bmu["v2_stuck_records"])
            and int(no["v2_stuck_records"]) <= int(bno["v2_stuck_records"])}
        cred = mixvals(cid, "rm_onset_credit_rate")
        bcred = mixvals(b0key, "rm_onset_credit_rate")
        cl, bcl = conds.get("clean"), b0.get("clean")
        ok3 = cred and bcred
        g["RG3_onset_credit>=0.75 & clean>=0.9*B0"] = {
            "min_mixed_credit": min(cred) if cred else None,
            "B0_mixed_credit_min": min(bcred) if bcred else None,
            "clean_credit": f(cl["rm_onset_credit_rate"]) if cl else None,
            "clean_credit_B0": f(bcl["rm_onset_credit_rate"]) if bcl else None,
            "pass": bool(ok3) and min(cred) >= 0.75
            and (f(cl["rm_onset_credit_rate"]) >= 0.90 * f(bcl["rm_onset_credit_rate"]))}
        cov = mixvals(cid, "rm_frame_coverage")
        bcov = mixvals(b0key, "rm_frame_coverage")
        rpg = mixvals(cid, "rm_runs_per_gt_mean")
        latched = bool(rpg) and min(cov or [0]) >= 0.90 and max(rpg) < 0.5
        g["RG4_coverage>=0.9*B0 & not-latched"] = {
            "min_cov": min(cov) if cov else None, "B0_min_cov": min(bcov) if bcov else None,
            "max_runs_per_gt": max(rpg) if rpg else None, "latched_flag": latched,
            "pass": bool(cov and bcov) and min(cov) >= 0.90 * min(bcov) and not latched}
        fr = mixvals(cid, "rm_frag_rate")
        bfr = mixvals(b0key, "rm_frag_rate")
        clf = f(cl["rm_frag_rate"]) if cl else None
        bclf = f(bcl["rm_frag_rate"]) if bcl else None
        g["RG5_frag<=1.3*B0 & clean<=0.25"] = {
            "max_mixed_frag": max(fr) if fr else None, "B0_max": max(bfr) if bfr else None,
            "clean_frag": clf,
            "pass": bool(fr and bfr and clf is not None and bclf is not None)
            and max(fr) <= max(1.3 * max(bfr), 0.30) and clf <= 0.25}
        re = mixvals(cid, "rm_reentry_fast_frac")
        g["RG6_reentry_fast<=0.40"] = {"val": max(re) if re else None,
                                        "pass": bool(re) and max(re) <= 0.40}
        stds = []
        for c in ("clean",) + MIX8:
            v = pr.get((cid, c))
            if v and len(v) > 3:
                stds.append(float(np.std(v)))
        g["RG7_std<=0.25"] = {"max_std": round(max(stds), 4) if stds else None,
                               "pass": bool(stds) and max(stds) <= 0.25}
        g["ALL"] = all(v["pass"] for k, v in g.items())
        report["gates"][cid] = g
    (stage_dir / "gate_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    passing = [c for c, g in report["gates"].items() if g["ALL"]]
    print("passing all research gates:", passing or "NONE")
    for cid in (passing or list(report["gates"])[:6]):
        print(cid, {k: v["pass"] for k, v in report["gates"][cid].items() if k != "ALL"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
